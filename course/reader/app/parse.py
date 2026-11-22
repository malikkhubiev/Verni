from __future__ import annotations

import re
from pathlib import Path
from typing import Any

RE_DAY_H1 = re.compile(r"^#\s+День\s+(\d+)\.\s*(.+?)\s*$")
RE_BLOCK_H2 = re.compile(r"^##\s+Блок\s+(\d+)\.\s*(.+?)\s*$")
RE_PRACTICE_H3 = re.compile(r"^###\s+Практика\s+дня\s+(\d+)\.\s*(.+?)\s*$")
RE_TASK_H4 = re.compile(r"^####\s+Шаг\s+(\d+)\.\s*(.+?)\s*$")
RE_SITUATION_H4 = re.compile(r"^####\s+Ситуация\s+(\d+)\.\s*(.+?)\s*$")
# Старый ярлык #### Задание … читаем как шаг
RE_TASK_H4_LEGACY = re.compile(r"^####\s+Задание\s+(\d+)\.\s*(.+?)\s*$")
RE_COMPLETION = re.compile(r"^##\s+Завершение\s+дня\s*$")
RE_OTHER_H2 = re.compile(r"^##\s+(.+)$")
RE_OTHER_H3 = re.compile(r"^###\s+(.+)$")
RE_OTHER_H4 = re.compile(r"^####\s+(.+)$")
RE_OTHER_H5 = re.compile(r"^#####\s+(.+)$")
RE_GOAL = re.compile(r"^>\s*\*\*Цель\s+(дня|блока|практики):\*\*\s*(.*)$")
RE_ANNOUNCE_MARK = re.compile(r"^>\s*\*\*Анонс\*\*\s*$")
RE_SUMMARY_MARK = re.compile(r"^>\s*\*\*Резюме\*\*\s*$")
RE_QUOTE = re.compile(r"^>\s?(.*)$")
RE_TABLE_ROW = re.compile(r"^\|.+\|$")
RE_TABLE_SEP = re.compile(r"^\|[\s:|-]+\|$")


def inline_md(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r'<code class="rule">\1</code>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    return text


def _split_table_cells(line: str) -> list[str]:
    inner = line.strip()
    if inner.startswith("|"):
        inner = inner[1:]
    if inner.endswith("|"):
        inner = inner[:-1]
    return [c.strip() for c in inner.split("|")]


def _is_table_sep(line: str) -> bool:
    if not RE_TABLE_SEP.match(line.strip()):
        return False
    cells = _split_table_cells(line)
    if not cells:
        return False
    return all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells)


def parse_body(lines: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    para: list[str] = []
    quote: list[str] = []
    list_items: list[str] = []
    list_ordered: bool | None = None
    i = 0

    def flush_para() -> None:
        if para:
            out.append({"type": "p", "html": inline_md(" ".join(para))})
            para.clear()

    def flush_quote() -> None:
        if quote:
            out.append({"type": "quote", "html": inline_md("<br>".join(quote))})
            quote.clear()

    def flush_list() -> None:
        nonlocal list_ordered
        if list_ordered is not None:
            out.append(
                {
                    "type": "ol" if list_ordered else "ul",
                    "items": [inline_md(x) for x in list_items],
                }
            )
            list_items.clear()
            list_ordered = None

    def end_blocks() -> None:
        flush_quote()
        flush_para()
        flush_list()

    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped == "---":
            end_blocks()
            i += 1
            continue

        m5 = RE_OTHER_H5.match(raw)
        if m5:
            end_blocks()
            out.append({"type": "h5", "text": m5.group(1).strip()})
            i += 1
            continue

        m4 = RE_OTHER_H4.match(raw)
        if m4:
            end_blocks()
            out.append({"type": "h4", "text": m4.group(1).strip()})
            i += 1
            continue

        m3 = RE_OTHER_H3.match(raw)
        if m3 and not RE_PRACTICE_H3.match(raw):
            end_blocks()
            out.append({"type": "h3", "text": m3.group(1).strip()})
            i += 1
            continue

        # GFM table: header | sep | rows...
        if (
            RE_TABLE_ROW.match(stripped)
            and i + 1 < len(lines)
            and _is_table_sep(lines[i + 1].strip())
        ):
            end_blocks()
            headers = _split_table_cells(stripped)
            i += 2
            rows: list[list[str]] = []
            while i < len(lines):
                row_line = lines[i].strip()
                if not RE_TABLE_ROW.match(row_line) or _is_table_sep(row_line):
                    break
                cells = _split_table_cells(row_line)
                # pad / trim to header width
                if len(cells) < len(headers):
                    cells = cells + [""] * (len(headers) - len(cells))
                elif len(cells) > len(headers):
                    cells = cells[: len(headers)]
                rows.append(cells)
                i += 1
            out.append(
                {
                    "type": "table",
                    "headers": [inline_md(h) for h in headers],
                    "rows": [[inline_md(c) for c in row] for row in rows],
                }
            )
            continue

        if RE_QUOTE.match(raw):
            flush_para()
            flush_list()
            quote.append(RE_QUOTE.match(raw).group(1))
            i += 1
            continue

        m_num = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        m_bul = re.match(r"^[-*]\s+(.*)$", stripped)
        if m_num or m_bul:
            flush_quote()
            flush_para()
            ordered = bool(m_num)
            if list_ordered is not None and list_ordered != ordered:
                flush_list()
            list_ordered = ordered
            list_items.append(m_num.group(2) if m_num else m_bul.group(1))
            i += 1
            continue

        flush_quote()
        flush_list()
        para.append(stripped)
        i += 1

    end_blocks()
    return out


def extract_leading_goal(lines: list[str]) -> tuple[str, list[str]]:
    """Extract goal markdown from a leading `> **Цель …:**` blockquote.

    Preserves newlines so lists and multi-paragraph goals stay valid markdown.
    """
    if not lines:
        return "", lines
    i = 0
    while i < len(lines) and (not lines[i].strip() or lines[i].strip() == "---"):
        i += 1
    if i >= len(lines) or not RE_GOAL.match(lines[i]):
        return "", lines[i:]
    parts = [RE_GOAL.match(lines[i]).group(2)]
    i += 1
    while i < len(lines) and RE_QUOTE.match(lines[i]) and not (
        RE_GOAL.match(lines[i])
        or RE_ANNOUNCE_MARK.match(lines[i])  # legacy: skip if still present
        or RE_SUMMARY_MARK.match(lines[i])
    ):
        parts.append(RE_QUOTE.match(lines[i]).group(1))
        i += 1
    while i < len(lines) and (not lines[i].strip() or lines[i].strip() == "---"):
        i += 1
    goal = "\n".join(parts).strip()
    return goal, lines[i:]


def _trim_body_md(lines: list[str]) -> str:
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    if lines and lines[-1].strip() == "---":
        lines = lines[:-1]
        while lines and not lines[-1].strip():
            lines = lines[:-1]
    return "\n".join(lines).strip()


def _skip_blanks(lines: list[str], start: int = 0) -> int:
    i = start
    while i < len(lines) and not lines[i].strip():
        i += 1
    return i


def extract_marked_section(
    lines: list[str], mark_re: re.Pattern[str]
) -> tuple[str, list[str]]:
    """If lines begin with a mark, collect content until --- / next mark / end."""
    i = _skip_blanks(lines)
    if i >= len(lines) or not mark_re.match(lines[i]):
        return "", lines[i:]
    i += 1
    collected: list[str] = []
    while i < len(lines):
        raw = lines[i]
        if raw.strip() == "---":
            i += 1
            break
        if RE_ANNOUNCE_MARK.match(raw) or RE_SUMMARY_MARK.match(raw):
            break
        collected.append(raw)
        i += 1
    i = _skip_blanks(lines, i)
    return _trim_body_md(collected), lines[i:]


def split_section_parts(lines: list[str]) -> tuple[str, str, str]:
    """Return goal, body_md, summary_md from a section buffer.

    Legacy `> **Анонс**` sections are skipped so they do not pollute body_md.
    """
    goal, rest = extract_leading_goal(lines)
    _, rest = extract_marked_section(rest, RE_ANNOUNCE_MARK)

    summary_at: int | None = None
    for idx, raw in enumerate(rest):
        if RE_SUMMARY_MARK.match(raw):
            summary_at = idx
            break

    if summary_at is None:
        return goal, _trim_body_md(rest), ""

    body_md = _trim_body_md(rest[:summary_at])
    summary_md, _ = extract_marked_section(rest[summary_at:], RE_SUMMARY_MARK)
    return goal, body_md, summary_md


def _set_parsed_md(target: dict[str, Any], key: str, md: str) -> None:
    text = (md or "").strip()
    target[f"{key}_md"] = text
    target[key] = parse_body(text.splitlines()) if text else []


def parse_day_file(path: Path) -> dict[str, Any] | None:
    lines = path.read_text(encoding="utf-8").splitlines()

    day_num: int | None = None
    day_title = ""
    day_goal = ""
    sections: list[dict[str, Any]] = []

    block: dict[str, Any] | None = None
    practice: dict[str, Any] | None = None
    item: dict[str, Any] | None = None
    other: dict[str, Any] | None = None
    buf: list[str] = []

    def flush_buf_into(target: dict[str, Any] | None) -> None:
        nonlocal buf
        if target is None:
            buf = []
            return
        if target.get("kind") in ("task", "situation", "step"):
            body_md = _trim_body_md(buf)
            target["body_md"] = body_md
            target["body"] = parse_body(buf)
            buf = []
            return

        goal, body_md, summary_md = split_section_parts(buf)
        if goal and not target.get("goal"):
            target["goal"] = goal

        if target.get("kind") in ("block", "practice"):
            if summary_md or "summary_md" not in target:
                _set_parsed_md(target, "summary", summary_md)
            existing = target.get("body_md", "")
            if existing and body_md:
                target["body_md"] = (existing.rstrip() + "\n\n" + body_md).strip()
                target["body"] = target.get("body", []) + parse_body(body_md.splitlines())
            elif body_md:
                target["body_md"] = body_md
                target["body"] = parse_body(body_md.splitlines())
            elif "body_md" not in target:
                target["body_md"] = ""
                target["body"] = target.get("body", [])
            target.setdefault("summary_md", "")
            target.setdefault("summary", [])
        else:
            existing = target.get("body_md", "")
            if existing and body_md:
                merged = (existing.rstrip() + "\n\n" + body_md).strip()
                target["body_md"] = merged
            elif body_md:
                target["body_md"] = body_md
            elif "body_md" not in target:
                target["body_md"] = ""
            target["body"] = target.get("body", []) + parse_body(
                (body_md or "").splitlines()
            )
        buf = []

    def close_item() -> None:
        nonlocal item
        if item is None:
            return
        flush_buf_into(item)
        if practice is not None:
            practice.setdefault("items", []).append(item)
        item = None

    def close_practice() -> None:
        nonlocal practice
        close_item()
        if practice is None:
            return
        flush_buf_into(practice)
        sections.append(practice)
        practice = None

    def close_block() -> None:
        nonlocal block
        if block is None:
            return
        flush_buf_into(block)
        sections.append(block)
        block = None

    def close_other() -> None:
        nonlocal other
        if other is None:
            return
        flush_buf_into(other)
        sections.append(other)
        other = None

    def close_all_content() -> None:
        close_item()
        close_practice()
        close_block()
        close_other()

    i = 0
    while i < len(lines):
        line = lines[i]

        m = RE_DAY_H1.match(line)
        if m:
            close_all_content()
            day_num = int(m.group(1))
            day_title = m.group(2).strip()
            i += 1
            goal_lines: list[str] = []
            while i < len(lines) and not (
                RE_BLOCK_H2.match(lines[i])
                or RE_PRACTICE_H3.match(lines[i])
                or RE_COMPLETION.match(lines[i])
                or RE_OTHER_H2.match(lines[i])
            ):
                goal_lines.append(lines[i])
                i += 1
            day_goal, _ = extract_leading_goal(goal_lines)
            continue

        m = RE_BLOCK_H2.match(line)
        if m:
            close_all_content()
            block = {
                "kind": "block",
                "number": int(m.group(1)),
                "title": m.group(2).strip(),
                "goal": "",
                "body_md": "",
                "body": [],
                "summary_md": "",
                "summary": [],
            }
            buf = []
            i += 1
            continue

        m = RE_PRACTICE_H3.match(line)
        if m:
            close_item()
            close_practice()
            close_block()
            close_other()
            practice = {
                "kind": "practice",
                "number": int(m.group(1)),
                "title": m.group(2).strip(),
                "goal": "",
                "body_md": "",
                "body": [],
                "summary_md": "",
                "summary": [],
                "items": [],
            }
            buf = []
            i += 1
            continue

        # Резюме практики стоит после ситуаций — не кладём его в тело ситуации
        if practice is not None and RE_SUMMARY_MARK.match(line):
            close_item()
            if buf:
                flush_buf_into(practice)
            i += 1
            sum_buf: list[str] = []
            while i < len(lines) and not (
                RE_BLOCK_H2.match(lines[i])
                or RE_PRACTICE_H3.match(lines[i])
                or RE_COMPLETION.match(lines[i])
                or RE_OTHER_H2.match(lines[i])
                or RE_TASK_H4.match(lines[i])
                or RE_TASK_H4_LEGACY.match(lines[i])
                or RE_SITUATION_H4.match(lines[i])
            ):
                sum_buf.append(lines[i])
                i += 1
            _set_parsed_md(practice, "summary", _trim_body_md(sum_buf))
            continue

        # H4 практики: Шаг (канон), Ситуация, устаревшее Задание
        m = RE_TASK_H4.match(line) or RE_SITUATION_H4.match(line) or RE_TASK_H4_LEGACY.match(line)
        if m:
            if practice is not None and item is None and buf:
                flush_buf_into(practice)
            close_item()
            item = {
                "kind": "step",
                "number": int(m.group(1)),
                "title": m.group(2).strip(),
                "body_md": "",
                "body": [],
            }
            buf = []
            i += 1
            continue

        if RE_COMPLETION.match(line):
            close_all_content()
            other = {
                "kind": "completion",
                "title": "Завершение дня",
                "goal": "",
                "body_md": "",
                "body": [],
            }
            buf = []
            i += 1
            continue

        m2 = RE_OTHER_H2.match(line)
        if m2:
            close_all_content()
            other = {
                "kind": "section",
                "title": m2.group(1).strip(),
                "goal": "",
                "body_md": "",
                "body": [],
            }
            buf = []
            i += 1
            continue

        if block or practice or item or other:
            buf.append(line)
        i += 1

    close_all_content()

    if day_num is None:
        return None

    return {
        "day": day_num,
        "title": day_title,
        "goal": day_goal,
        "sections": sections,
    }


def load_course(day_files: list[tuple[int, Path]], course_title: str) -> dict[str, Any]:
    days: list[dict[str, Any]] = []
    for _num, path in day_files:
        parsed = parse_day_file(path)
        if parsed is not None:
            days.append(parsed)
    return {"course": course_title, "days": days}
