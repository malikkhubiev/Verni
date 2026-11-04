#!/usr/bin/env python3
"""Hooks: поднять MAX-слушатель для отчётов (задания из MAX не принимаются)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_BOT = ROOT / "max_bot"
if str(MAX_BOT) not in sys.path:
    sys.path.insert(0, str(MAX_BOT))


def _ensure_bot() -> str:
    try:
        from ensure_running import ensure_all

        # Work = отчёты агента; Admin = кнопки статистики
        return ensure_all()
    except Exception as exc:
        return f"ensure-error:{exc}"


CONTEXT = """MAX: два бота.
1. Work (`python -m max_bot`) — только отчёты агента (hook поднимает сам).
2. Админка «Верни себе себя» (`python -m max_bot admin`) — статистика по кнопкам, не для отчётов агента.
3. Задания из MAX НЕ принимаются. Задачи — только в чате Cursor.
4. Отчёты в Work (1–2 на задачу):
   Set-Location max_bot; python -c "from report import report; report('…')"
"""


def main() -> None:
    event = sys.argv[1] if len(sys.argv) > 1 else "unknown"
    bot_status = _ensure_bot()
    ctx = CONTEXT + f"\nСтатус слушателя: {bot_status}"
    out: dict = {}
    if event == "sessionStart":
        out["additional_context"] = ctx
    elif event == "beforeSubmitPrompt":
        out["continue"] = True
        out["additional_context"] = ctx
    elif event == "stop":
        # Не подхватываем inbox — заданий из MAX больше нет.
        out = {}
    else:
        out["additional_context"] = ctx
    sys.stdout.write(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
