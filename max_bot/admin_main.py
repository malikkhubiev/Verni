"""Admin-бот MAX («Верни себе себя»): статистика по кнопкам."""

from __future__ import annotations

from max_sender import answer_callback, inline_keyboard, send, send_long
from stats import fetch_command

BOT = "admin"

# Воронка — одна кнопка на весь ряд; Платежи и UTM — по половине ряда.
MENU_BUTTONS = [
    [
        {"type": "callback", "text": "Воронка", "payload": "stats:funnel"},
    ],
    [
        {"type": "callback", "text": "Платежи", "payload": "stats:pay"},
        {"type": "callback", "text": "UTM", "payload": "stats:utm"},
    ],
]

KIND_TITLE = {
    "funnel": "Воронка",
    "utm": "UTM",
    "pay": "Платежи",
}


def _menu_attachments():
    return [inline_keyboard(MENU_BUTTONS)]


def send_menu(chat_id: int, *, greeting: bool = False) -> None:
    text = (
        "Админка «Верни себе себя».\n"
        "Отчёты агента — в боте Work.\n\n"
        "Выберите отчёт:"
        if greeting
        else "Выберите отчёт:"
    )
    send(text, chat_id, attachments=_menu_attachments(), bot=BOT)


def on_bot_started(chat_id: int) -> None:
    send_menu(chat_id, greeting=True)


def on_start(chat_id: int) -> None:
    send_menu(chat_id, greeting=True)


def _send_stats(kind: str, chat_id: int, *, with_menu: bool = True) -> None:
    try:
        text = fetch_command(kind)
        send_long(
            text,
            chat_id,
            attachments=_menu_attachments() if with_menu else None,
            bot=BOT,
        )
    except Exception as exc:
        send(
            f"Не удалось получить статистику:\n{exc}",
            chat_id,
            attachments=_menu_attachments() if with_menu else None,
            bot=BOT,
        )


def handle_callback(payload: str, chat_id: int, callback_id: str) -> None:
    p = (payload or "").strip()
    labels = {
        "stats:funnel": "Воронка…",
        "stats:utm": "UTM…",
        "stats:pay": "Платежи…",
    }
    try:
        answer_callback(callback_id, notification=labels.get(p, "OK"), bot=BOT)
    except Exception as exc:
        print(f"[admin] answer_callback failed: {exc}", flush=True)

    if p.startswith("stats:"):
        kind = p.split(":", 1)[1]
        if kind not in KIND_TITLE:
            send_menu(chat_id)
            return
        _send_stats(kind, chat_id)
        return

    send_menu(chat_id)


def handle_command(text: str, chat_id: int) -> bool:
    low = (text or "").strip().lower()
    if low == "ping":
        send("pong", chat_id, attachments=_menu_attachments(), bot=BOT)
        return True
    send_menu(chat_id, greeting=False)
    return True
