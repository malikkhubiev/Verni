"""
Посредник MAX: два бота.

  work  — отчёты Cursor (report)
  admin — админка-статистика (кнопки)

    from max_sender import send
    send("готово")                 # → Work
    send("…", bot="admin")         # → Admin
"""

from __future__ import annotations

import json
import os
import sys
import time

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

_DIR = os.path.dirname(os.path.abspath(__file__))
API = "https://platform-api2.max.ru"
MAX_TEXT = 4000
BOTS = ("work", "admin")

_configs: dict[str, dict] = {}
_markers: dict[str, object] = {}


def _config_path() -> str:
    return os.path.join(_DIR, "max_config.json")


def _chat_file(bot: str) -> str:
    return os.path.join(_DIR, f"chat_id_{bot}.txt")


def _normalize_bot(bot: str | None) -> str:
    name = (bot or os.environ.get("MAX_BOT") or "work").strip().lower()
    if name not in BOTS:
        raise ValueError(f"Неизвестный бот: {bot!r}. Допустимо: {', '.join(BOTS)}")
    return name


def _load_raw() -> dict:
    path = _config_path()
    raw: dict = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f) or {}
    # Старый формат {token, chat_id} → считаем work (обратная совместимость)
    if "token" in raw and "work" not in raw:
        return {"work": {"token": raw.get("token", ""), "chat_id": raw.get("chat_id")}}
    return raw


def _load_config(bot: str = "work") -> dict:
    bot = _normalize_bot(bot)
    if bot in _configs:
        return _configs[bot]

    raw = _load_raw()
    section = dict(raw.get(bot) or {})
    cfg = {
        "bot": bot,
        "token": section.get("token") or "",
        "chat_id": section.get("chat_id"),
    }

    # Env overrides
    if bot == "work":
        cfg["token"] = os.environ.get("MAX_WORK_TOKEN") or os.environ.get("MAX_BOT_TOKEN") or cfg["token"]
        if os.environ.get("MAX_WORK_CHAT_ID") or os.environ.get("MAX_CHAT_ID"):
            cfg["chat_id"] = int(os.environ.get("MAX_WORK_CHAT_ID") or os.environ["MAX_CHAT_ID"])
    else:
        cfg["token"] = os.environ.get("MAX_ADMIN_TOKEN") or cfg["token"]
        if os.environ.get("MAX_ADMIN_CHAT_ID"):
            cfg["chat_id"] = int(os.environ["MAX_ADMIN_CHAT_ID"])

    if not cfg.get("chat_id"):
        path = _chat_file(bot)
        # legacy chat_id.txt только для work
        legacy = os.path.join(_DIR, "chat_id.txt") if bot == "work" else None
        for candidate in (path, legacy):
            if candidate and os.path.exists(candidate):
                try:
                    cfg["chat_id"] = int(open(candidate, encoding="utf-8").read().strip())
                    break
                except ValueError:
                    pass

    _configs[bot] = cfg
    return cfg


def save_chat_id(chat_id, bot: str = "work"):
    bot = _normalize_bot(bot)
    with open(_chat_file(bot), "w", encoding="utf-8") as f:
        f.write(str(chat_id))
    cfg = _load_config(bot)
    cfg["chat_id"] = int(chat_id)


def _headers(bot: str = "work"):
    cfg = _load_config(bot)
    return {"Authorization": cfg["token"], "Content-Type": "application/json"}


def inline_keyboard(rows: list[list[dict]]) -> dict:
    return {"type": "inline_keyboard", "payload": {"buttons": rows}}


def send(text, chat_id=None, notify=True, attachments=None, bot: str = "work"):
    bot = _normalize_bot(bot)
    cfg = _load_config(bot)
    cid = chat_id or cfg.get("chat_id")
    if not cid:
        raise RuntimeError(
            f"chat_id не задан для бота «{bot}». Напишите ему /start или укажите в max_config.json"
        )
    if not cfg.get("token"):
        raise RuntimeError(f"Токен бота «{bot}» не задан в max_config.json")

    body: dict = {"text": text, "notify": notify}
    if attachments is not None:
        body["attachments"] = attachments

    r = requests.post(
        f"{API}/messages?chat_id={cid}",
        headers=_headers(bot),
        json=body,
        verify=False,
        timeout=30,
    )
    if r.status_code not in (200, 201):
        raise RuntimeError(f"MAX API [{bot}] {r.status_code}: {r.text[:300]}")
    return r.json()


def send_long(text, chat_id=None, notify=True, attachments=None, bot: str = "work"):
    chunk = MAX_TEXT - 80
    if len(text) <= chunk:
        return [send(text, chat_id, notify, attachments=attachments, bot=bot)]
    parts = [text[i : i + chunk] for i in range(0, len(text), chunk)]
    out = []
    for i, part in enumerate(parts, 1):
        prefix = f"[{i}/{len(parts)}]\n" if len(parts) > 1 else ""
        last = i == len(parts)
        out.append(
            send(
                prefix + part,
                chat_id,
                notify if i == 1 else False,
                attachments=attachments if last else None,
                bot=bot,
            )
        )
        if i < len(parts):
            time.sleep(0.25)
    return out


def send_burst(text, count, chat_id=None, delay=0.15, bot: str = "work"):
    results = []
    for _ in range(count):
        results.append(send(text, chat_id, notify=True, bot=bot))
        time.sleep(delay)
    return results


def answer_callback(callback_id: str, *, notification: str | None = None, message: dict | None = None, bot: str = "admin"):
    if not callback_id:
        return None
    body: dict = {}
    if notification is not None:
        body["notification"] = notification
    if message is not None:
        body["message"] = message
    if not body:
        body["notification"] = "OK"
    r = requests.post(
        f"{API}/answers",
        headers=_headers(bot),
        params={"callback_id": callback_id},
        json=body,
        verify=False,
        timeout=30,
    )
    if r.status_code not in (200, 201):
        raise RuntimeError(f"MAX answers [{bot}] {r.status_code}: {r.text[:300]}")
    return r.json() if r.text else None


def _api_get(path, params=None, bot: str = "work"):
    r = requests.get(
        f"{API}{path}",
        headers={"Authorization": _load_config(bot)["token"]},
        params=params or {},
        verify=False,
        timeout=95,
    )
    if r.status_code != 200:
        raise RuntimeError(f"MAX API [{bot}] {r.status_code}: {r.text[:300]}")
    return r.json()


def _extract_chat_id(update):
    return (
        update.get("chat_id")
        or update.get("message", {}).get("recipient", {}).get("chat_id")
        or update.get("recipient", {}).get("chat_id")
        or (update.get("callback") or {}).get("user", {}).get("user_id")
    )


def _extract_text(update):
    msg = update.get("message") or {}
    return (msg.get("body") or {}).get("text", "").strip()


def _handler_module(bot: str):
    import importlib

    name = "admin_main" if bot == "admin" else "main"
    if name in sys.modules:
        importlib.reload(sys.modules[name])
    else:
        importlib.import_module(name)
    return sys.modules[name]


def _on_update(update, bot: str):
    ut = update.get("update_type")
    handler = _handler_module(bot)

    if ut == "message_callback":
        cb = update.get("callback") or {}
        callback_id = cb.get("callback_id") or ""
        payload = (cb.get("payload") or "").strip()
        chat_id = _extract_chat_id(update) or _load_config(bot).get("chat_id")
        print(f"[{bot}] callback payload={payload!r} chat_id={chat_id}", flush=True)
        if chat_id:
            save_chat_id(chat_id, bot=bot)
        try:
            if chat_id and payload and hasattr(handler, "handle_callback"):
                handler.handle_callback(payload, int(chat_id), callback_id)
            elif callback_id:
                answer_callback(callback_id, notification="OK", bot=bot)
        except Exception as exc:
            print(f"[{bot}] callback error: {exc}", flush=True)
            if callback_id:
                try:
                    answer_callback(callback_id, notification="Ошибка", bot=bot)
                except Exception:
                    pass
            if chat_id:
                try:
                    send(f"Ошибка кнопки: {exc}", int(chat_id), bot=bot)
                except Exception:
                    pass
        return

    chat_id = _extract_chat_id(update)
    if not chat_id:
        return
    save_chat_id(chat_id, bot=bot)

    if ut == "bot_started":
        if hasattr(handler, "on_bot_started"):
            handler.on_bot_started(int(chat_id))
        elif hasattr(handler, "send_menu"):
            handler.send_menu(int(chat_id), greeting=True)
        else:
            send("Бот готов.", chat_id, bot=bot)
        return

    text = _extract_text(update)
    if not text or update.get("message", {}).get("sender", {}).get("is_bot"):
        return

    if text in {"/start", "start"} and hasattr(handler, "on_start"):
        handler.on_start(int(chat_id))
        return

    if hasattr(handler, "handle_command"):
        handler.handle_command(text, int(chat_id))


def poll_once(bot: str = "work", marker=None):
    bot = _normalize_bot(bot)
    params = {
        "timeout": 30,
        "limit": 100,
        "types": "message_created,bot_started,message_callback",
    }
    if marker is not None:
        params["marker"] = marker
    data = _api_get("/updates", params, bot=bot)
    new_marker = data.get("marker", marker)
    _markers[bot] = new_marker
    for upd in data.get("updates") or []:
        _on_update(upd, bot)
    return new_marker


def run(bot: str = "work"):
    """Long Polling для одного бота."""
    bot = _normalize_bot(bot)
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    cfg = _load_config(bot)
    if not cfg.get("token"):
        print(f"Ошибка: нет token для бота «{bot}» в max_config.json")
        sys.exit(1)

    print(f"Слушаю MAX [{bot}] (chat_id={cfg.get('chat_id')})...")
    marker = None
    while True:
        try:
            marker = poll_once(bot, marker)
        except KeyboardInterrupt:
            print("\nСтоп.")
            break
        except Exception as e:
            print(f"Ошибка polling [{bot}]: {e}")
            time.sleep(5)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "work"
    run(which)
