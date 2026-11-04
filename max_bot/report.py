"""Краткие отчёты Cursor → бот Work (не админка)."""

from __future__ import annotations

from max_sender import send, send_long

BOT = "work"


def report(text: str, *, burst: int = 0) -> None:
    """Отправить краткий статус в Work MAX-чат."""
    msg = (text or "").strip()
    if not msg:
        return
    if burst and burst > 1:
        from max_sender import send_burst

        send_burst(msg, burst, bot=BOT)
        return
    if len(msg) > 3500:
        send_long(msg, bot=BOT)
    else:
        send(msg, bot=BOT)


if __name__ == "__main__":
    import sys

    report(" ".join(sys.argv[1:]) or "ping")
