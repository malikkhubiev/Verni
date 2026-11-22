from __future__ import annotations

from pathlib import Path

READER_DIR = Path(__file__).resolve().parent.parent
COURSE_DIR = READER_DIR.parent
POLITBURO_DIR = COURSE_DIR / "Политбюро"
STATIC_DIR = READER_DIR / "static"

# Статический снимок сайта (GitHub Pages / отдельный репозиторий)
PUBLISH_DIR = COURSE_DIR / "mat"
PUBLISH_REMOTE = "https://github.com/malikkhubiev/mat.git"
PUBLISH_BRANCH = "main"

COURSE_TITLE = "Верни себе себя"

DAYS_MD = POLITBURO_DIR / "Дни.md"
DAYS_GOALS_MD = POLITBURO_DIR / "Дни + Цели.md"
TOC_MD = POLITBURO_DIR / "Содержание.md"
FULL_MD = POLITBURO_DIR / "Курс полный.md"
SKILLS_MD = POLITBURO_DIR / "Сквозные навыки.md"
SKILLSET_MD = POLITBURO_DIR / "Уникальные навыки 7 дней.md"

PHILOSOPHY_DEFAULTS = {
    "skills": """### 1. Самостоятельное мышление

Не принимать чужое «надо» без осмысления

### 2. Декомпозиция

Разбирать сложное на понятные составляющие

### 3. Поиск первопричины

Не бороться с симптомом, а находить источник

### 4. Упрощение и оптимизация

Убирать лишнее, заменять неэффективное

### 5. Управление состоянием

Создавать условия для нужного состояния

### 6. Постепенное усложнение

Выходить на следующий уровень без перегрузки

### 7. Измерение прогресса

Замечать улучшения и стремиться к новым результатам

### 8. Осознанный выбор

Не плыть по инерции, а самостоятельно определять направление
""",
    "skillset": "",
}


def day_path(num: int) -> Path:
    return COURSE_DIR / f"День {num}.md"


def find_day_files() -> list[tuple[int, Path]]:
    files: list[tuple[int, Path]] = []
    for path in COURSE_DIR.glob("День *.md"):
        name = path.name
        if not name.startswith("День ") or not name.endswith(".md"):
            continue
        mid = name[len("День ") : -len(".md")].strip()
        if mid.isdigit():
            files.append((int(mid), path))
    files.sort(key=lambda x: x[0])
    return files
