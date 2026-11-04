"""Поднять слушатели MAX в фоне: Work (отчёты) и при необходимости Admin."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
REPO_ROOT = _DIR.parent
INBOX = _DIR / "inbox"


def _pid_file(bot: str) -> Path:
    return INBOX / f"listener_{bot}.pid"


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        if sys.platform == "win32":
            import ctypes

            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = ctypes.windll.kernel32.OpenProcess(  # type: ignore[attr-defined]
                PROCESS_QUERY_LIMITED_INFORMATION, False, pid
            )
            if handle:
                ctypes.windll.kernel32.CloseHandle(handle)  # type: ignore[attr-defined]
                return True
            return False
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def is_running(bot: str = "work") -> bool:
    path = _pid_file(bot)
    INBOX.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        # legacy listener.pid → считаем work
        if bot == "work":
            legacy = INBOX / "listener.pid"
            if legacy.exists():
                try:
                    return _pid_alive(int(legacy.read_text(encoding="utf-8").strip()))
                except ValueError:
                    return False
        return False
    try:
        pid = int(path.read_text(encoding="utf-8").strip())
    except ValueError:
        return False
    return _pid_alive(pid)


def ensure(bot: str = "work") -> str:
    bot = (bot or "work").strip().lower()
    if is_running(bot):
        return f"already-running:{bot}"
    INBOX.mkdir(parents=True, exist_ok=True)
    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS  # type: ignore[attr-defined]
    log = INBOX / f"listener_{bot}.log"
    env = os.environ.copy()
    env["MAX_BOT"] = bot
    with log.open("a", encoding="utf-8") as out:
        proc = subprocess.Popen(
            [sys.executable, "-m", "max_bot", bot],
            cwd=str(REPO_ROOT),
            stdout=out,
            stderr=out,
            env=env,
            creationflags=creationflags,
            start_new_session=(sys.platform != "win32"),
        )
    _pid_file(bot).write_text(str(proc.pid), encoding="utf-8")
    if bot == "work":
        (INBOX / "listener.pid").write_text(str(proc.pid), encoding="utf-8")
    return f"started:{bot}:{proc.pid}"


def ensure_all() -> str:
    return f"{ensure('work')}; {ensure('admin')}"


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "work"
    if which in {"all", "both"}:
        print(ensure_all())
    else:
        print(ensure(which))
