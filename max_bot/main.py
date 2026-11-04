"""Work-бот MAX: только отчёты Cursor. Задания не принимает."""

from __future__ import annotations

from max_sender import send

BOT = "work"


def on_bot_started(chat_id: int) -> None:
    send(
        "Work онлайн.\n"
        "Сюда Cursor шлёт краткие отчёты о работе.\n"
        "Задания не принимаю — пишите в чат Cursor.",
        chat_id,
        bot=BOT,
    )


def on_start(chat_id: int) -> None:
    on_bot_started(chat_id)


def handle_command(text: str, chat_id: int) -> bool:
    low = (text or "").strip().lower()
    if low in {"help", "/help", "?", "ping", "status"}:
        if low == "ping":
            send("pong", chat_id, bot=BOT)
        else:
            send(
                "Work: канал отчётов агента.\n"
                "Задачи — только в Cursor.\n"
                "Статистика проекта — в боте «Верни себе себя» (админка).",
                chat_id,
                bot=BOT,
            )
        return True

    send(
        "Задания сюда не принимаю.\n"
        "Напишите задачу в Cursor — сюда придут только отчёты.",
        chat_id,
        bot=BOT,
    )
    return True
