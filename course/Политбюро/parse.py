"""Общие регулярки и разбор Дни.md / Содержание.md / файлов дней."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

RE_DAY_H1 = re.compile(r"^#\s+День\s+(\d+)\.\s*(.+?)\s*$")
RE_DAY_H2 = re.compile(r"^##\s+День\s+(\d+)\.\s*(.+?)\s*$")
RE_BLOCK_H2 = re.compile(r"^##\s+Блок\s+(\d+)\.\s*(.+?)\s*$")
RE_PRACTICE_H3 = re.compile(r"^###\s+Практика\s+дня\s+(\d+)\.\s*(.+?)\s*$")
RE_TASK_H4 = re.compile(r"^####\s+Задание\s+(\d+)\.\s*(.+?)\s*$")
RE_SITUATION_H4 = re.compile(r"^####\s+Ситуация\s+(\d+)\.\s*(.+?)\s*$")
RE_COMPLETION_H2 = re.compile(r"^##\s+Завершение\s+дня\s*$")

RE_GOAL_DAY = re.compile(r"^>\s*\*\*Цель\s+дня:\*\*\s*(.*)$")
RE_GOAL_BLOCK = re.compile(r"^>\s*\*\*Цель\s+блока:\*\*\s*(.*)$")
RE_GOAL_PRACTICE = re.compile(r"^>\s*\*\*Цель\s+практики:\*\*\s*(.*)$")
RE_QUOTE_CONT = re.compile(r"^>\s?(.*)$")

RE_DAYS_GOAL = re.compile(r"^\*\*Цель:\*\*\s*(.*)$")

RE_TOC_BLOCK = re.compile(
    r"^(\d+)\.\s+\*\*Блок\s+(\d+)\.\s*(.+?)\*\*(?:\s*[—–-]\s*(.*))?$"
)
RE_TOC_PRACTICE = re.compile(r"^\*\*Практика\s+дня\s+(\d+)\.\s*(.+?)\*\*\s*$")
RE_TOC_TASK = re.compile(r"^(\d+)\.\s+\*\*Задание\s+(\d+)\.\s*(.+?)\*\*\s*$")
RE_TOC_SITUATION = re.compile(r"^(\d+)\.\s+\*\*Ситуация\s+(\d+)\.\s*(.+?)\*\*\s*$")
RE_TOC_COMPLETION = re.compile(r"^\*\*Завершение\s+дня\*\*\s*$")
RE_TOC_COMPLETION_MAIN = re.compile(r"^-\s+\*\*Главная мысль дня:\*\*\s*(.*)$")
RE_TOC_COMPLETION_RESULT = re.compile(r"^-\s+\*\*Результат практики:\*\*\s*(.*)$")
RE_TOC_COMPLETION_NEXT = re.compile(r"^-\s+\*\*Следующий шаг:\*\*\s*(.*)$")


def course_dir() -> Path:
    return Path(__file__).resolve().parent.parent


def politburo_dir() -> Path:
    return Path(__file__).resolve().parent


def day_path(num: int) -> Path:
    return course_dir() / f"День {num}.md"


def find_day_files() -> list[tuple[int, Path]]:
    files: list[tuple[int, Path]] = []
    for path in course_dir().glob("День *.md"):
        m = re.match(r"^День\s+(\d+)\.md$", path.name)
        if m:
            files.append((int(m.group(1)), path))
    files.sort(key=lambda x: x[0])
    return files


def _read_multiline_goal(lines: list[str], start: int, first: str) -> tuple[str, int]:
    parts = [first.strip()]
    i = start + 1
    while i < len(lines):
        m = RE_QUOTE_CONT.match(lines[i])
        if not m:
            break
        # новая цель / другой блок цитаты с меткой — стоп
        if re.match(r"^>\s*\*\*Цель\s+", lines[i]):
            break
        parts.append(m.group(1).strip())
        i += 1
    text = " ".join(p for p in parts if p)
    text = re.sub(r"\s+", " ", text).strip()
    return text, i


def parse_days_md(text: str) -> list[dict[str, Any]]:
    """Разбор Дни.md: только номер, название и цель."""
    lines = text.splitlines()
    days: list[dict[str, Any]] = []
    i = 0
    while i < len(lines):
        m = RE_DAY_H2.match(lines[i])
        if not m:
            i += 1
            continue
        num = int(m.group(1))
        title = m.group(2).strip()
        goal = ""
        i += 1
        while i < len(lines) and not RE_DAY_H2.match(lines[i]):
            gm = RE_DAYS_GOAL.match(lines[i])
            if gm:
                parts = [gm.group(1).strip()]
                i += 1
                while i < len(lines) and lines[i].strip() and not RE_DAY_H2.match(lines[i]) and not RE_DAYS_GOAL.match(lines[i]):
                    parts.append(lines[i].strip())
                    i += 1
                goal = re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip()
                continue
            i += 1
        days.append({"day": num, "title": title, "goal": goal})
    return days


def parse_toc_md(text: str) -> list[dict[str, Any]]:
    """Разбор Содержание.md в структуру дней."""
    lines = text.splitlines()
    days: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    section: str | None = None  # blocks | tasks | situations | None
    i = 0

    def ensure() -> dict[str, Any]:
        nonlocal current
        assert current is not None
        return current

    while i < len(lines):
        line = lines[i]
        m = RE_DAY_H2.match(line)
        if m:
            current = {
                "day": int(m.group(1)),
                "title": m.group(2).strip(),
                "goal": "",
                "blocks": [],
                "practices": [],
                "completion": False,
                "completion_main": "",
                "completion_result": "",
                "completion_next": "",
            }
            days.append(current)
            section = None
            i += 1
            continue

        if current is None:
            i += 1
            continue

        m_goal = RE_GOAL_DAY.match(line)
        if m_goal:
            goal, i = _read_multiline_goal(lines, i, m_goal.group(1))
            current["goal"] = goal
            continue

        m_practice = RE_TOC_PRACTICE.match(line)
        if m_practice:
            practice = {
                "number": int(m_practice.group(1)),
                "title": m_practice.group(2).strip(),
                "goal": "",
                "tasks": [],
                "situations": [],
            }
            current["practices"].append(practice)
            section = "practice"
            i += 1
            # цель практики сразу после
            if i < len(lines):
                mg = RE_GOAL_PRACTICE.match(lines[i])
                if mg:
                    g, i = _read_multiline_goal(lines, i, mg.group(1))
                    practice["goal"] = g
            continue

        if line.strip() == "**Блоки:**":
            section = "blocks"
            i += 1
            continue
        if line.strip() == "**Задания:**":
            section = "tasks"
            i += 1
            continue
        if line.strip() == "**Ситуации:**":
            section = "situations"
            i += 1
            continue

        if RE_TOC_COMPLETION.match(line):
            current["completion"] = True
            section = "completion"
            i += 1
            continue

        if section == "blocks":
            mb = RE_TOC_BLOCK.match(line)
            if mb:
                current["blocks"].append(
                    {
                        "number": int(mb.group(2)),
                        "title": mb.group(3).strip(),
                        "goal": (mb.group(4) or "").strip(),
                    }
                )
                i += 1
                continue

        if section == "tasks" and current["practices"]:
            mt = RE_TOC_TASK.match(line)
            if mt:
                current["practices"][-1]["tasks"].append(
                    {"number": int(mt.group(2)), "title": mt.group(3).strip()}
                )
                i += 1
                continue

        if section == "situations" and current["practices"]:
            ms = RE_TOC_SITUATION.match(line)
            if ms:
                current["practices"][-1]["situations"].append(
                    {"number": int(ms.group(2)), "title": ms.group(3).strip()}
                )
                i += 1
                continue

        if section == "completion":
            mm = RE_TOC_COMPLETION_MAIN.match(line)
            if mm:
                current["completion_main"] = mm.group(1).strip()
                i += 1
                continue
            mr = RE_TOC_COMPLETION_RESULT.match(line)
            if mr:
                current["completion_result"] = mr.group(1).strip()
                i += 1
                continue
            mn = RE_TOC_COMPLETION_NEXT.match(line)
            if mn:
                current["completion_next"] = mn.group(1).strip()
                i += 1
                continue

        i += 1

    return days


def replace_quote_goal(lines: list[str], start: int, label: str, new_goal: str) -> int:
    """Заменяет блок цитаты цели, начиная со строки start. Возвращает индекс после блока."""
    end = start + 1
    while end < len(lines) and RE_QUOTE_CONT.match(lines[end]) and not re.match(
        r"^>\s*\*\*Цель\s+", lines[end]
    ):
        end += 1
    new_line = f"> **{label}:** {new_goal}"
    lines[start:end] = [new_line]
    return start + 1
