#!/usr/bin/env python3
"""Локальный запуск: backend (TG polling + ЮKassa sync).

Использование (из корня репозитория):
    python start_local.py
    python start_local.py --reload

Ctrl+C останавливает процесс.
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
LOG_DIR = ROOT / ".local_run"
BACKEND_LOG = LOG_DIR / "backend.log"


def _load_dotenv(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    text = path.read_text(encoding="utf-8-sig")
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        out[key.strip()] = val.strip().strip('"').strip("'")
    return out


def _kill_pid(pid: int) -> None:
    if pid <= 0:
        return
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                check=False,
            )
        else:
            os.kill(pid, signal.SIGTERM)
    except OSError:
        pass


def _wait_health(base: str, timeout: float = 60.0) -> bool:
    url = f"{base.rstrip('/')}/api/health"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                if resp.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.7)
    return False


def _spawn(cmd: list[str], *, cwd: Path, env: dict[str, str], log_path: Path) -> subprocess.Popen:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_f = open(log_path, "a", encoding="utf-8")
    log_f.write(f"\n===== start {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n")
    log_f.flush()
    kwargs: dict = {
        "cwd": str(cwd),
        "env": env,
        "stdout": log_f,
        "stderr": subprocess.STDOUT,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    return subprocess.Popen(cmd, **kwargs)


def main() -> int:
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    parser = argparse.ArgumentParser(description="Локальный запуск backend")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--reload",
        action="store_true",
        help="uvicorn --reload",
    )
    args = parser.parse_args()

    local_base = f"http://{args.host}:{args.port}"
    file_env = _load_dotenv(BACKEND / ".env")

    env = os.environ.copy()
    env.update(file_env)

    # Локальный режим: polling TG-бота, без принудительного webhook от production URL.
    env["APP_ENV"] = "development"
    env["APP_BASE_URL"] = local_base
    env["TELEGRAM_MODE"] = "polling"
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")

    def say(*a: object) -> None:
        print(*a, flush=True)

    say("=== Локальный стек ===")
    say(f"Backend:  {local_base}  (TG polling + API)")
    say(f"Логи:     {LOG_DIR}")
    say("Ctrl+C — остановить всё\n")

    uvicorn_cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        args.host,
        "--port",
        str(args.port),
    ]
    if args.reload:
        uvicorn_cmd.append("--reload")

    procs: list[subprocess.Popen] = []
    try:
        env["PYTHONUNBUFFERED"] = "1"
        backend = _spawn(uvicorn_cmd, cwd=BACKEND, env=env, log_path=BACKEND_LOG)
        procs.append(backend)
        say(f"backend pid={backend.pid}")

        if not _wait_health(local_base, timeout=75):
            say("Backend не ответил на /api/health — смотри .local_run/backend.log")
            return 1
        say("backend health OK")

        say(f"\nГотово. Админка web: {local_base}/admin\n")

        while True:
            for p in procs:
                code = p.poll()
                if code is not None:
                    say(f"Процесс pid={p.pid} завершился с кодом {code}")
                    return code or 1
            time.sleep(1.0)
    except KeyboardInterrupt:
        say("\nОстановка…")
        return 0
    finally:
        for p in procs:
            if p.poll() is None:
                _kill_pid(p.pid)


if __name__ == "__main__":
    raise SystemExit(main())
