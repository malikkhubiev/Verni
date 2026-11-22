from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .paths import COURSE_TITLE, DAYS_GOALS_MD, DAYS_MD, FULL_MD, TOC_MD, day_path
from .write_day import _wrap_goal


def _slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"\s+", "-", text.strip())
    return text


def render_days_only(days: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for day in days:
        lines.append(f"## День {day['day']}. {day['title']}\n")
    return "\n".join(lines).rstrip() + "\n"


def render_days_with_goals(days: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for day in days:
        lines.append(f"## День {day['day']}. {day['title']}\n")
        goal = (day.get("goal") or "").strip()
        if goal:
            if "\n" in goal:
                lines.append("**Цель:**\n")
                lines.append(f"{goal}\n")
            else:
                lines.append(f"**Цель:** {goal}\n")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_toc(days: list[dict[str, Any]]) -> str:
    parts: list[str] = [
        f"# Курс «{COURSE_TITLE}». {len(days)} дней\n\n",
        "> Сводное оглавление всех дней курса. Только структура и цели.\n\n",
        "---\n\n",
    ]

    for day in days:
        parts.append(f"## День {day['day']}. {day['title']}\n\n")
        if day.get("goal"):
            parts.append(f"{_wrap_goal('дня', day['goal'])}\n\n")

        blocks = [s for s in day.get("sections") or [] if s["kind"] == "block"]
        practices = [s for s in day.get("sections") or [] if s["kind"] == "practice"]
        completion = next(
            (s for s in day.get("sections") or [] if s["kind"] == "completion"), None
        )

        if blocks:
            parts.append("**Блоки:**\n\n")
            for block in blocks:
                parts.append(
                    f"{block['number']}. **Блок {block['number']}. {block['title']}**\n"
                )
                if block.get("goal"):
                    parts.append(f"{_wrap_goal('блока', block['goal'])}\n\n")
                else:
                    parts.append("\n")

        for practice in practices:
            # Шаги практики живут внутри практики, не отдельным разделом оглавления
            parts.append(
                f"**Практика дня {practice['number']}. {practice['title']}**\n\n"
            )
            if practice.get("goal"):
                parts.append(f"{_wrap_goal('практики', practice['goal'])}\n\n")

        if completion:
            parts.append("**Завершение дня**\n\n")

        parts.append("---\n\n")

    return "".join(parts)


def render_full_course(days: list[dict[str, Any]]) -> str:
    toc_lines = ["## Оглавление\n\n"]
    for day in days:
        title = day.get("title") or ""
        if title:
            toc_lines.append(
                f"{day['day']}. [День {day['day']}. {title}](#день-{day['day']}-{_slugify(title)})\n"
            )
        else:
            toc_lines.append(f"{day['day']}. День {day['day']}\n")

    day_texts: list[str] = []
    for day in days:
        path = day_path(day["day"])
        if path.exists():
            day_texts.append(path.read_text(encoding="utf-8").strip())

    parts = [
        f"# Курс «{COURSE_TITLE}». 14 дней\n\n",
        "> Полная версия курса: все 14 дней в одном файле.\n\n",
        "---\n\n",
        "".join(toc_lines),
        "\n---\n\n",
        "\n\n---\n\n".join(day_texts),
        "\n",
    ]
    return "".join(parts)


def write_derived(days: list[dict[str, Any]]) -> None:
    DAYS_MD.parent.mkdir(parents=True, exist_ok=True)
    DAYS_MD.write_text(render_days_only(days), encoding="utf-8", newline="\n")
    DAYS_GOALS_MD.write_text(
        render_days_with_goals(days), encoding="utf-8", newline="\n"
    )
    TOC_MD.write_text(render_toc(days), encoding="utf-8", newline="\n")
    FULL_MD.write_text(render_full_course(days), encoding="utf-8", newline="\n")


def write_all(course: dict[str, Any], write_day_fn) -> None:
    """Write every day file then regenerate derived artifacts."""
    for day in course["days"]:
        write_day_fn(day_path(day["day"]), day)
    write_derived(course["days"])
