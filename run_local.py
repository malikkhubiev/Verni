#!/usr/bin/env python3
"""Один скрипт для локальной разработки: backend (TG polling).

    python run_local.py
    python run_local.py --reload

Ctrl+C останавливает всё.
Эквивалент: python start_local.py
На VPS вместо этого: bash deploy/setup_vps.sh  (см. deploy/)
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
    # Переиспользуем проверенный лаунчер; этот файл — стабильная точка входа.
    sys.path.insert(0, str(ROOT))
    sys.argv = [str(ROOT / "start_local.py"), *sys.argv[1:]]
    runpy.run_path(str(ROOT / "start_local.py"), run_name="__main__")


if __name__ == "__main__":
    main()
