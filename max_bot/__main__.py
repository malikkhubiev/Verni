"""Точки входа:
  python -m max_bot           → Work (отчёты)
  python -m max_bot work
  python -m max_bot admin     → админка-статистика
"""

from __future__ import annotations

import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from max_sender import run

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "work"
    if which in {"-h", "--help", "help"}:
        print(__doc__)
        raise SystemExit(0)
    run(which)
