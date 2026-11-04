#!/usr/bin/env python3
"""Локальный запуск: backend (TG polling + ЮKassa sync) + MAX-бот статистики/отчётов.

Использование (из корня репозитория):
    python start_local.py
    python start_local.py --stats-once
    python start_local.py --api https://million.up.railway.app --stats-once

Ctrl+C останавливает оба процесса.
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
MAX_BOT = ROOT / "max_bot"
PID_DIR = MAX_BOT / "inbox"
LOG_DIR = ROOT / ".local_run"
BACKEND_LOG = LOG_DIR / "backend.log"
MAX_LOG = LOG_DIR / "max_bot.log"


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


def _stop_old_max_listener() -> None:
    for name in ("listener.pid", "listener_work.pid", "listener_admin.pid"):
        pid_file = PID_DIR / name
        if not pid_file.exists():
            continue
        try:
            pid = int(pid_file.read_text(encoding="utf-8").strip())
        except ValueError:
            continue
        _kill_pid(pid)
        try:
            pid_file.unlink(missing_ok=True)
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

    parser = argparse.ArgumentParser(description="Локальный запуск backend + MAX")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--api",
        default="",
        help="База API для статистики MAX (иначе APP_BASE_URL из backend/.env или local)",
    )
    parser.add_argument(
        "--stats-local",
        action="store_true",
        help="Брать статистику с локального backend, а не с прода",
    )
    parser.add_argument(
        "--stats-once",
        action="store_true",
        help="После старта один раз отправить статистику в Admin MAX",
    )
    parser.add_argument(
        "--menu-once",
        action="store_true",
        help="После старта прислать меню кнопок в Admin MAX",
    )
    parser.add_argument(
        "--no-max",
        action="store_true",
        help="Не поднимать слушатели MAX (Work + Admin)",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="uvicorn --reload",
    )
    args = parser.parse_args()

    local_base = f"http://{args.host}:{args.port}"
    file_env = _load_dotenv(BACKEND / ".env")
    # По умолчанию статистика с локального backend (вместе со стеком).
    # Для прода: --api https://….up.railway.app
    prod_base = (file_env.get("APP_BASE_URL") or "").rstrip("/")
    # Локальный стек → локальная статистика. Прод: --api <url из .env>.
    stats_base = args.api.rstrip("/") if args.api else local_base
    hint_prod = (
        prod_base
        if prod_base and "127.0.0.1" not in prod_base and "localhost" not in prod_base
        else ""
    )

    env = os.environ.copy()
    env.update(file_env)

    # Локальный режим: polling TG-бота, без принудительного webhook от production URL.
    env["APP_ENV"] = "development"
    env["APP_BASE_URL"] = local_base
    env["TELEGRAM_MODE"] = "polling"
    env["STATS_API_BASE"] = stats_base
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")

    def say(*a: object) -> None:
        print(*a, flush=True)

    say("=== Локальный стек ===")
    say(f"Backend:  {local_base}  (TG polling + API)")
    say(f"Stats →:  {stats_base}")
    if hint_prod and hint_prod != stats_base:
        say(f"(прод из .env: {hint_prod} — для него: --api {hint_prod})")
    say(f"MAX:      {'off' if args.no_max else 'Work (отчёты) + Admin (стата)'}")
    say(f"Логи:     {LOG_DIR}")
    say("Ctrl+C — остановить всё\n")

    _stop_old_max_listener()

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

        if not args.no_max:
            PID_DIR.mkdir(parents=True, exist_ok=True)
            for bot_name, log_name in (("work", "max_work.log"), ("admin", "max_admin.log")):
                proc = _spawn(
                    [sys.executable, "-m", "max_bot", bot_name],
                    cwd=ROOT,
                    env={**env, "MAX_BOT": bot_name},
                    log_path=LOG_DIR / log_name,
                )
                procs.append(proc)
                (PID_DIR / f"listener_{bot_name}.pid").write_text(str(proc.pid), encoding="utf-8")
                if bot_name == "work":
                    (PID_DIR / "listener.pid").write_text(str(proc.pid), encoding="utf-8")
                say(f"max_{bot_name} pid={proc.pid}")

        if args.menu_once or args.stats_once:
            time.sleep(1.2)

        if args.menu_once:
            say("Шлю меню кнопок в Admin MAX…")
            code = subprocess.call(
                [
                    sys.executable,
                    "-u",
                    "-c",
                    "from max_sender import _load_config\n"
                    "from admin_main import send_menu\n"
                    "cfg=_load_config('admin')\n"
                    "cid=cfg.get('chat_id')\n"
                    "assert cid, 'NO_ADMIN_CHAT'\n"
                    "send_menu(int(cid), greeting=True)\n"
                    "print('menu_sent')\n",
                ],
                cwd=str(MAX_BOT),
                env=env,
            )
            if code != 0:
                say("Меню не отправлено — напишите /start боту «Верни себе себя».")

        if args.stats_once:
            say("Отправляю статистику в Admin MAX…")
            code = subprocess.call(
                [
                    sys.executable,
                    "-u",
                    "-c",
                    "from max_sender import _load_config, send, send_long\n"
                    "from stats import fetch_full_report\n"
                    "cfg=_load_config('admin')\n"
                    "if not cfg.get('chat_id'):\n"
                    "    print('NO_CHAT_ID')\n"
                    "    raise SystemExit(2)\n"
                    "parts=fetch_full_report()\n"
                    "for i,p in enumerate(parts):\n"
                    "    if i==0: send(p, notify=True, bot='admin')\n"
                    "    else: send_long(p, notify=False, bot='admin')\n"
                    "print('stats_sent', len(parts))\n",
                ],
                cwd=str(MAX_BOT),
                env=env,
            )
            if code == 2:
                say("Нет chat_id Admin: напишите /start боту «Верни себе себя».")
            elif code != 0:
                say("Не удалось отправить статистику в Admin.")

        say(f"\nГотово. Админка web: {local_base}/admin")
        say("MAX Work = отчёты агента; MAX Admin = кнопки статистики\n")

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
        _stop_old_max_listener()


if __name__ == "__main__":
    raise SystemExit(main())
