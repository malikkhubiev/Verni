"""Автопубликация: экспорт + push в GitHub при любом изменении."""

from __future__ import annotations

import os
import subprocess
import threading
import time
from pathlib import Path

from .export_static import export_static
from .paths import PUBLISH_BRANCH, PUBLISH_DIR, PUBLISH_REMOTE, STATIC_DIR

_timer_lock = threading.Lock()
_publish_lock = threading.Lock()
_timer: threading.Timer | None = None
_watcher_started = False
_DEBOUNCE_SEC = 3.0
_POLL_SEC = 1.5
_last_error: str | None = None
_last_ok_at: float | None = None
_last_result: dict[str, object] | None = None


def _enabled() -> bool:
    return os.environ.get("READER_PUBLISH", "1").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }


def _run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _ensure_repo(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    git_dir = dest / ".git"
    if not git_dir.exists():
        children = [p for p in dest.iterdir() if p.name != ".git"]
        if not children:
            cloned = _run(
                ["git", "clone", PUBLISH_REMOTE, str(dest)],
                cwd=dest.parent,
            )
            if cloned.returncode != 0:
                init = _run(["git", "init", "-b", PUBLISH_BRANCH], cwd=dest)
                if init.returncode != 0:
                    raise RuntimeError(init.stderr or init.stdout or "git init failed")
                _run(["git", "remote", "add", "origin", PUBLISH_REMOTE], cwd=dest)
        else:
            init = _run(["git", "init", "-b", PUBLISH_BRANCH], cwd=dest)
            if init.returncode != 0:
                raise RuntimeError(init.stderr or init.stdout or "git init failed")
            remotes = _run(["git", "remote"], cwd=dest)
            if "origin" not in (remotes.stdout or ""):
                _run(["git", "remote", "add", "origin", PUBLISH_REMOTE], cwd=dest)

    remotes = _run(["git", "remote", "get-url", "origin"], cwd=dest)
    if remotes.returncode != 0:
        _run(["git", "remote", "add", "origin", PUBLISH_REMOTE], cwd=dest)
    elif (remotes.stdout or "").strip() != PUBLISH_REMOTE:
        _run(["git", "remote", "set-url", "origin", PUBLISH_REMOTE], cwd=dest)

    _run(["git", "branch", "-M", PUBLISH_BRANCH], cwd=dest)


def _git_identity_ok(dest: Path) -> bool:
    name = _run(["git", "config", "user.name"], cwd=dest)
    email = _run(["git", "config", "user.email"], cwd=dest)
    return bool((name.stdout or "").strip() and (email.stdout or "").strip())


def _log(msg: str) -> None:
    print(f"[publish] {msg}", flush=True)


def publish_now(*, message: str | None = None) -> dict[str, object]:
    """Собрать сайт и сразу запушить. Вызывается только автоматически."""
    global _last_error, _last_ok_at, _last_result

    if not _enabled():
        result: dict[str, object] = {
            "ok": True,
            "skipped": True,
            "reason": "READER_PUBLISH disabled",
        }
        _last_result = result
        return result

    if not _publish_lock.acquire(blocking=False):
        # Уже идёт публикация — повторим чуть позже
        schedule_publish(delay=max(_DEBOUNCE_SEC, 2.0))
        return {"ok": True, "deferred": True}

    dest = PUBLISH_DIR
    try:
        _ensure_repo(dest)
        export_static(dest)

        if not _git_identity_ok(dest):
            env_name = os.environ.get("GIT_AUTHOR_NAME") or "reader-publish"
            env_email = os.environ.get("GIT_AUTHOR_EMAIL") or "reader-publish@local"
        else:
            env_name = None
            env_email = None

        status = _run(["git", "status", "--porcelain"], cwd=dest)
        if status.returncode != 0:
            raise RuntimeError(status.stderr or "git status failed")
        if not (status.stdout or "").strip():
            _last_error = None
            _last_ok_at = time.time()
            result = {"ok": True, "changed": False, "path": str(dest)}
            _last_result = result
            _log("без изменений — push не нужен")
            return result

        add = _run(["git", "add", "-A"], cwd=dest)
        if add.returncode != 0:
            raise RuntimeError(add.stderr or "git add failed")

        msg = message or f"update site {time.strftime('%Y-%m-%d %H:%M:%S')}"
        env = os.environ.copy()
        if env_name and env_email:
            env["GIT_AUTHOR_NAME"] = env_name
            env["GIT_AUTHOR_EMAIL"] = env_email
            env["GIT_COMMITTER_NAME"] = env_name
            env["GIT_COMMITTER_EMAIL"] = env_email
            commit_cmd = [
                "git",
                "-c",
                f"user.name={env_name}",
                "-c",
                f"user.email={env_email}",
                "commit",
                "-m",
                msg,
            ]
        else:
            commit_cmd = ["git", "commit", "-m", msg]

        commit = subprocess.run(
            commit_cmd,
            cwd=str(dest),
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        if commit.returncode != 0:
            raise RuntimeError(commit.stderr or commit.stdout or "git commit failed")

        pushed = _run(["git", "push", "-u", "origin", PUBLISH_BRANCH], cwd=dest)
        if pushed.returncode != 0:
            raise RuntimeError(
                pushed.stderr
                or pushed.stdout
                or "git push failed — проверь авторизацию GitHub"
            )

        _last_error = None
        _last_ok_at = time.time()
        result = {"ok": True, "changed": True, "pushed": True, "path": str(dest)}
        _last_result = result
        _log(f"запушено в {PUBLISH_REMOTE}")
        return result
    except Exception as exc:  # noqa: BLE001
        _last_error = str(exc)
        result = {"ok": False, "error": _last_error, "path": str(dest)}
        _last_result = result
        _log(f"ошибка: {_last_error}")
        return result
    finally:
        _publish_lock.release()


def schedule_publish(*, delay: float = _DEBOUNCE_SEC) -> None:
    """Несколько правок подряд = один автоматический push."""
    global _timer

    if not _enabled():
        return

    def _fire() -> None:
        publish_now()

    with _timer_lock:
        if _timer is not None:
            _timer.cancel()
        _timer = threading.Timer(delay, _fire)
        _timer.daemon = True
        _timer.start()


def _watch_signature() -> tuple[tuple[str, float, int], ...]:
    """Сигнатура static/: правки html/css/js → автопубликация.

    Контент дней/философии пушится через schedule_publish() из service —
    Политбюро не смотрим, иначе migrate() при экспорте зациклит push.
    """
    if not STATIC_DIR.exists():
        return ()
    items: list[tuple[str, float, int]] = []
    for path in STATIC_DIR.glob("*"):
        if not path.is_file():
            continue
        try:
            st = path.stat()
        except OSError:
            continue
        items.append((path.name, st.st_mtime_ns, st.st_size))
    items.sort()
    return tuple(items)


def _watcher_loop() -> None:
    prev = _watch_signature()
    while True:
        time.sleep(_POLL_SEC)
        if not _enabled():
            continue
        cur = _watch_signature()
        if cur != prev:
            prev = cur
            _log("обнаружены изменения — публикация…")
            schedule_publish()


def start_auto_publish() -> None:
    """Старт: сразу пуш + вотчер на все дальнейшие правки."""
    global _watcher_started

    if not _enabled():
        _log("автопубликация выключена (READER_PUBLISH=0)")
        return

    _log("автопубликация включена → GitHub mat")
    schedule_publish(delay=1.0)

    if _watcher_started:
        return
    _watcher_started = True
    thread = threading.Thread(target=_watcher_loop, name="reader-publish-watch", daemon=True)
    thread.start()


def publish_status() -> dict[str, object]:
    return {
        "dir": str(PUBLISH_DIR),
        "remote": PUBLISH_REMOTE,
        "last_error": _last_error,
        "last_ok_at": _last_ok_at,
        "last_result": _last_result,
        "enabled": _enabled(),
        "watcher": _watcher_started,
    }
