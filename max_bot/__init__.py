"""MAX-бот: отчёты и long-polling. Запуск: python -m max_bot"""

from __future__ import annotations

import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from max_sender import send, send_burst, send_long  # noqa: F401
from report import report  # noqa: F401
