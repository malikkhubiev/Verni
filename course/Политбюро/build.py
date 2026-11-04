from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Настройки
# ---------------------------------------------------------------------------

COURSE_TITLE = "Верни себе себя"
FULL_OUTPUT = "Курс_полный.md"
TOC_OUTPUT = "Содержание.md"
DAYS_OUTPUT = "Дни.md"
DAY_SEPARATOR = "\n\n---\n\n"

# Иерархия из content/Оформление дня.md, §12:
# H1 день → H2 блоки → H3 практика → H4 задания/ситуации → H2 «Завершение дня»
RE_DAY_H1 = re.compile(r"^#\s+День\s+(\d+)\.\s*(.+?)\s*$")
RE_BLOCK_H2 = re.compile(r"^##\s+Блок\s+(\d+)\.\s*(.+?)\s*$")
RE_PRACTICE_H3 = re.compile(r"^###\s+Практика\s+дня\s+(\d+)\.\s*(.+?)\s*$")
RE_TASK_H4 = re.compile(r"^####\s+Задание\s+(\d+)\.\s*(.+?)\s*$")
RE_SITUATION_H4 = re.compile(r"^####\s+Ситуация\s+(\d+)\.\s*(.+?)\s*$")
RE_COMPLETION_H2 = re.compile(r"^##\s+Завершение\s+дня\s*$")

RE_GOAL_DAY = re.compile(r"^>\s*\*\*Цель\s+дня:\*\*\s*(.*)$")
RE_GOAL_BLOCK = re.compile(r"^>\s*\*\*Цель\s+блока:\*\*\s*(.*)$")
RE_GOAL_PRACTICE = re.compile(r"^>\s*\*\*Цель\s+практики:\*\*\s*(.*)$")
RE_QUOTE_LINE = re.compile(r"^>\s?(.*)$")

RE_COMPLETION_MAIN = re.compile(r"^\*\*Главная мысль дня:\*\*\s*(.*)$")
RE_COMPLETION_RESULT = re.compile(r"^\*\*Результат практики:\*\*\s*(.*)$")
RE_COMPLETION_NEXT = re.compile(r"^\*\*Следующий шаг:\*\*\s*(.*)$")


# ---------------------------------------------------------------------------
# Пути и поиск файлов дней
# ---------------------------------------------------------------------------

def _extract_day_number(path: Path) -> int | None:
    m = re.match(r"^День\s+(\d+)\.md$", path.name)
    return int(m.group(1)) if m else None


def find_day_files(directory: Path) -> list[tuple[int, Path]]:
    files: list[tuple[int, Path]] = []
    for path in directory.glob("День *.md"):
        num = _extract_day_number(path)
        if num is not None:
            files.append((num, path))
    files.sort(key=lambda x: x[0])
    return files


def warn_missing_days(found_numbers: set[int]) -> None:
    missing = [n for n in range(1, 15) if n not in found_numbers]
    if missing:
        print(
            f"[!] Не найдены файлы для дней: {', '.join(map(str, missing))}",
            file=sys.stderr,
        )


# ---------------------------------------------------------------------------
# Курс_полный.md
# ---------------------------------------------------------------------------

def extract_day_title(content: str) -> str:
    for line in content.splitlines():
        m = re.match(r"^#\s+День\s+\d+\.\s*(.+?)\s*$", line)
        if m:
            return m.group(1).strip()
    return ""


def _slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"\s+", "-", text.strip())
    return text


def build_full_toc(day_files: list[tuple[int, Path]], titles: dict[int, str]) -> str:
    lines: list[str] = ["## Оглавление\n\n"]
    for num, _path in day_files:
        title = titles.get(num, "")
        if title:
            lines.append(f"{num}. [День {num}. {title}](#день-{num}-{_slugify(title)})\n")
        else:
            lines.append(f"{num}. День {num}\n")
    return "".join(lines)


def merge_days(day_files: list[tuple[int, Path]]) -> str:
    contents: list[str] = []
    titles: dict[int, str] = {}

    for num, path in day_files:
        try:
            text = path.read_text(encoding="utf-8").strip()
        except Exception as exc:  # noqa: BLE001
            print(f"[!] Ошибка при чтении {path.name}: {exc}", file=sys.stderr)
            continue

        if not text:
            print(f"[!] Файл {path.name} пуст — пропущен", file=sys.stderr)
            continue

        contents.append(text)
        titles[num] = extract_day_title(text)

    if not contents:
        return ""

    parts: list[str] = [
        f"# Курс «{COURSE_TITLE}». 14 дней\n\n",
        "> Полная версия курса: все 14 дней в одном файле.\n\n",
        "---\n\n",
        build_full_toc(day_files, titles),
        "\n---\n\n",
        DAY_SEPARATOR.join(contents),
        "\n",
    ]
    return "".join(parts)


# ---------------------------------------------------------------------------
# Разбор дня → Содержание.md и Дни.md
# ---------------------------------------------------------------------------

def parse_day_file(path: Path) -> dict[str, Any] | None:
    lines = path.read_text(encoding="utf-8").splitlines()

    day_number: int | None = None
    day_title = ""
    day_goal = ""
    completion = False
    completion_summary = ""
    completion_main = ""
    completion_result = ""
    completion_next = ""
    completion_lines: list[str] = []

    blocks: list[dict[str, Any]] = []
    practices: list[dict[str, Any]] = []

    current_context: str | None = None
    current_block: dict[str, Any] | None = None
    current_practice: dict[str, Any] | None = None

    goal_kind: str | None = None
    goal_target: dict[str, Any] | None = None
    goal_parts: list[str] = []

    def flush_goal() -> None:
        nonlocal day_goal, goal_kind, goal_target, goal_parts
        if goal_kind is not None:
            text = " ".join(p.strip() for p in goal_parts if p.strip()).strip()
            if goal_kind == "day":
                day_goal = text
            elif goal_kind == "block" and goal_target is not None:
                goal_target["goal"] = text
            elif goal_kind == "practice" and goal_target is not None:
                goal_target["goal"] = text
        goal_kind = None
        goal_target = None
        goal_parts = []

    def start_practice(number: int, title: str) -> None:
        nonlocal current_practice, current_context, current_block
        current_practice = {
            "number": number,
            "title": title,
            "goal": "",
            "tasks": [],
            "situations": [],
        }
        practices.append(current_practice)
        current_context = "practice"

    def add_task(number: int, title: str) -> None:
        nonlocal current_context
        if current_practice is not None:
            current_practice["tasks"].append({"number": number, "title": title})
        current_context = "task"

    def add_situation(number: int, title: str) -> None:
        nonlocal current_context
        if current_practice is not None:
            current_practice["situations"].append({"number": number, "title": title})
        current_context = "situation"

    def start_completion() -> None:
        nonlocal completion, current_context, current_block, current_practice
        completion = True
        current_context = "completion"
        current_block = None
        current_practice = None

    for raw_line in lines:
        line = raw_line.rstrip()

        m = RE_DAY_H1.match(line)
        if m:
            flush_goal()
            day_number = int(m.group(1))
            day_title = m.group(2).strip()
            current_context = "day"
            current_block = None
            current_practice = None
            continue

        m = RE_PRACTICE_H3.match(line)
        if m:
            flush_goal()
            start_practice(int(m.group(1)), m.group(2).strip())
            continue

        m = RE_BLOCK_H2.match(line)
        if m:
            flush_goal()
            current_block = {
                "number": int(m.group(1)),
                "title": m.group(2).strip(),
                "goal": "",
            }
            blocks.append(current_block)
            current_context = "block"
            current_practice = None
            continue

        m = RE_TASK_H4.match(line)
        if m:
            flush_goal()
            add_task(int(m.group(1)), m.group(2).strip())
            continue

        m = RE_SITUATION_H4.match(line)
        if m:
            flush_goal()
            add_situation(int(m.group(1)), m.group(2).strip())
            continue

        if RE_COMPLETION_H2.match(line):
            flush_goal()
            start_completion()
            continue

        if line.startswith(">"):
            m_day = RE_GOAL_DAY.match(line)
            if m_day and current_context == "day":
                flush_goal()
                goal_kind = "day"
                goal_target = None
                goal_parts = [m_day.group(1)]
                continue

            m_block = RE_GOAL_BLOCK.match(line)
            if m_block and current_context == "block" and current_block is not None:
                flush_goal()
                goal_kind = "block"
                goal_target = current_block
                goal_parts = [m_block.group(1)]
                continue

            m_practice = RE_GOAL_PRACTICE.match(line)
            if m_practice and current_context == "practice" and current_practice is not None:
                flush_goal()
                goal_kind = "practice"
                goal_target = current_practice
                goal_parts = [m_practice.group(1)]
                continue

            if goal_kind is not None:
                mq = RE_QUOTE_LINE.match(line)
                if mq:
                    goal_parts.append(mq.group(1))
                    continue
            continue

        if goal_kind is not None:
            flush_goal()

        if current_context == "completion":
            if not line.strip() or line.strip() == "---":
                continue

            m_main = RE_COMPLETION_MAIN.match(line)
            if m_main:
                completion_main = m_main.group(1).strip()
                continue
            m_result = RE_COMPLETION_RESULT.match(line)
            if m_result:
                completion_result = m_result.group(1).strip()
                continue
            m_next = RE_COMPLETION_NEXT.match(line)
            if m_next:
                completion_next = m_next.group(1).strip()
                continue

            completion_lines.append(line)

    flush_goal()

    if day_number is None:
        return None

    if completion_lines:
        completion_summary = "\n".join(completion_lines).strip()

    blocks.sort(key=lambda b: b["number"])
    practices.sort(key=lambda p: p["number"])
    for p in practices:
        p["tasks"].sort(key=lambda t: t["number"])
        p["situations"].sort(key=lambda s: s["number"])

    return {
        "day": day_number,
        "title": day_title,
        "goal": day_goal,
        "blocks": blocks,
        "practices": practices,
        "completion": completion,
        "completion_summary": completion_summary,
        "completion_main": completion_main,
        "completion_result": completion_result,
        "completion_next": completion_next,
    }


def collect_all(day_files: list[tuple[int, Path]]) -> list[dict[str, Any]]:
    days: list[dict[str, Any]] = []
    for num, path in day_files:
        try:
            parsed = parse_day_file(path)
        except Exception as exc:  # noqa: BLE001
            print(f"[!] Ошибка при чтении {path.name}: {exc}", file=sys.stderr)
            continue

        if parsed is None:
            print(
                f"[!] В файле {path.name} не найден заголовок дня — пропущен",
                file=sys.stderr,
            )
            continue

        days.append(parsed)
    return days


def render_toc(days: list[dict[str, Any]]) -> str:
    parts: list[str] = [
        f"# Курс «{COURSE_TITLE}». {len(days)} дней\n\n",
        "> Сводное оглавление всех дней курса.\n\n",
        "---\n\n",
    ]

    for day in days:
        parts.append(f"## День {day['day']}. {day['title']}\n\n")

        if day["goal"]:
            parts.append(f"> **Цель дня:** {day['goal']}\n\n")

        if day["blocks"]:
            parts.append("**Блоки:**\n\n")
            for block in day["blocks"]:
                line = f"{block['number']}. **Блок {block['number']}. {block['title']}**"
                if block["goal"]:
                    line += f" — {block['goal']}"
                parts.append(line + "\n")
            parts.append("\n")

        for practice in day["practices"]:
            parts.append(f"**Практика дня {practice['number']}. {practice['title']}**\n\n")
            if practice["goal"]:
                parts.append(f"> **Цель практики:** {practice['goal']}\n\n")

            if practice["tasks"]:
                parts.append("**Задания:**\n\n")
                for task in practice["tasks"]:
                    parts.append(
                        f"{task['number']}. **Задание {task['number']}. {task['title']}**\n"
                    )
                parts.append("\n")

            if practice["situations"]:
                parts.append("**Ситуации:**\n\n")
                for situation in practice["situations"]:
                    parts.append(
                        f"{situation['number']}. **Ситуация {situation['number']}. {situation['title']}**\n"
                    )
                parts.append("\n")

        if day["completion"]:
            parts.append("**Завершение дня**\n\n")
            if day["completion_main"]:
                parts.append(f"- **Главная мысль дня:** {day['completion_main']}\n")
            if day["completion_result"]:
                parts.append(f"- **Результат практики:** {day['completion_result']}\n")
            if day["completion_next"]:
                parts.append(f"- **Следующий шаг:** {day['completion_next']}\n")
            if day["completion_main"] or day["completion_result"] or day["completion_next"]:
                parts.append("\n")

        parts.append("---\n\n")

    return "".join(parts)


def render_days_summary(days: list[dict[str, Any]]) -> str:
    """Краткий список дней с целями — напрямую из разбора, без Содержание.md."""
    lines: list[str] = []
    for day in days:
        title = f"День {day['day']}. {day['title']}"
        goal = re.sub(r"\s+", " ", day["goal"].strip()) if day["goal"] else ""
        block = f"## {title}\n\n"
        if goal:
            block += f"**Цель:** {goal}\n"
        lines.append(block)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Точка входа
# ---------------------------------------------------------------------------

def main() -> int:
    out_dir = Path(__file__).resolve().parent
    course_dir = out_dir.parent

    day_files = find_day_files(course_dir)
    if not day_files:
        print(
            "[!] Не найдено ни одного файла 'День N.md' в папке курса "
            f"({course_dir}).",
            file=sys.stderr,
        )
        return 1

    warn_missing_days({num for num, _ in day_files})

    # 1. Курс_полный.md
    merged = merge_days(day_files)
    if not merged:
        print("[!] Не удалось собрать ни одного дня.", file=sys.stderr)
        return 1
    full_path = out_dir / FULL_OUTPUT
    full_path.write_text(merged, encoding="utf-8")
    print(f"[ok] {FULL_OUTPUT}: {len(day_files)} дней")

    # 2. Содержание.md
    days = collect_all(day_files)
    if not days:
        print("[!] Не удалось разобрать ни одного дня.", file=sys.stderr)
        return 1
    toc_path = out_dir / TOC_OUTPUT
    toc_path.write_text(render_toc(days), encoding="utf-8", newline="\n")
    print(f"[ok] {TOC_OUTPUT}: {len(days)} дней")

    # 3. Дни.md — напрямую из разбора
    days_path = out_dir / DAYS_OUTPUT
    days_path.write_text(render_days_summary(days), encoding="utf-8", newline="\n")
    print(f"[ok] {DAYS_OUTPUT}: {len(days)} дней")

    print(f"[ok] Готово: {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
