"""Запуск редактора курса: python start.py"""

from __future__ import annotations

import uvicorn


def main() -> None:
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8765,
        reload=True,
        reload_dirs=["app", "static"],
    )


if __name__ == "__main__":
    main()
