from __future__ import annotations

import re
from pathlib import Path
from typing import Any


def _wrap_goal(kind: str, text: str) -> str:
    """Serialize a goal as a markdown blockquote, keeping multi-line markdown."""
    text = (text or "").strip()
    if not text:
        return f"> **Цель {kind}:**"
    lines = text.splitlines()
    if len(lines) == 1:
        return f"> **Цель {kind}:** {lines[0]}"
    out = [f"> **Цель {kind}:**", ">"]
    for line in lines:
        out.append(f"> {line}" if line.strip() else ">")
    return "\n".join(out)


def _append_marked_part(parts: list[str], label: str, text: str) -> None:
    """Always emit summary markers (mandatory), even when empty."""
    parts.append(f"> **{label}**")
    parts.append("")
    body = (text or "").strip()
    if body:
        parts.append(body)
        parts.append("")


def _section_md(sec: dict[str, Any]) -> str:
    kind = sec["kind"]
    parts: list[str] = []

    if kind == "block":
        parts.append(f"## Блок {sec['number']}. {sec['title']}")
        parts.append("")
        if sec.get("goal"):
            parts.append(_wrap_goal("блока", sec["goal"]))
            parts.append("")
        body = (sec.get("body_md") or "").strip()
        if body:
            parts.append(body)
            parts.append("")
        _append_marked_part(parts, "Резюме", sec.get("summary_md", ""))
        parts.append("---")
        parts.append("")
        return "\n".join(parts)

    if kind == "practice":
        parts.append(f"### Практика дня {sec['number']}. {sec['title']}")
        parts.append("")
        if sec.get("goal"):
            parts.append(_wrap_goal("практики", sec["goal"]))
            parts.append("")
        body = (sec.get("body_md") or "").strip()
        if body:
            parts.append(body)
            parts.append("")
        items = sec.get("items") or []
        for idx, item in enumerate(items):
            # Шаги практики (H4); kind в модели по-прежнему situation/task
            parts.append(f"#### Шаг {item['number']}. {item['title']}")
            parts.append("")
            item_body = (item.get("body_md") or "").strip()
            if item_body:
                parts.append(item_body)
                parts.append("")
            if idx < len(items) - 1:
                parts.append("---")
                parts.append("")
        _append_marked_part(parts, "Резюме", sec.get("summary_md", ""))
        parts.append("---")
        parts.append("")
        return "\n".join(parts)

    if kind == "completion":
        parts.append("## Завершение дня")
        parts.append("")
        body = (sec.get("body_md") or "").strip()
        if body:
            parts.append(body)
            parts.append("")
        return "\n".join(parts)

    # generic section
    parts.append(f"## {sec['title']}")
    parts.append("")
    body = (sec.get("body_md") or "").strip()
    if body:
        parts.append(body)
        parts.append("")
    parts.append("---")
    parts.append("")
    return "\n".join(parts)


def render_day_markdown(day: dict[str, Any]) -> str:
    parts: list[str] = [
        f"# День {day['day']}. {day['title']}",
        "",
    ]
    if day.get("goal"):
        parts.append(_wrap_goal("дня", day["goal"]))
        parts.append("")
    parts.append("---")
    parts.append("")

    for sec in day.get("sections") or []:
        parts.append(_section_md(sec))

    text = "\n".join(parts).rstrip() + "\n"
    # collapse excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def write_day_file(path: Path, day: dict[str, Any]) -> None:
    path.write_text(render_day_markdown(day), encoding="utf-8", newline="\n")
