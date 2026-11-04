"""
Собирает data.js из course/День 1.md … День 14.md для статического ридера.

Запуск:
  python course/reader/build_site.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COURSE = ROOT.parent

RE_DAY_H1 = re.compile(r"^#\s+День\s+(\d+)\.\s*(.+?)\s*$")
RE_BLOCK_H2 = re.compile(r"^##\s+Блок\s+(\d+)\.\s*(.+?)\s*$")
RE_PRACTICE_H3 = re.compile(r"^###\s+Практика\s+дня\s+(\d+)\.\s*(.+?)\s*$")
RE_TASK_H4 = re.compile(r"^####\s+Задание\s+(\d+)\.\s*(.+?)\s*$")
RE_SITUATION_H4 = re.compile(r"^####\s+Ситуация\s+(\d+)\.\s*(.+?)\s*$")
RE_COMPLETION = re.compile(r"^##\s+Завершение\s+дня\s*$")
RE_OTHER_H2 = re.compile(r"^##\s+(.+)$")
RE_OTHER_H3 = re.compile(r"^###\s+(.+)$")
RE_GOAL = re.compile(r"^>\s*\*\*Цель\s+(дня|блока|практики):\*\*\s*(.*)$")
RE_QUOTE = re.compile(r"^>\s?(.*)$")


def inline_md(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r'<code class="rule">\1</code>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    return text


def parse_body(lines: list[str]) -> list[dict]:
    out: list[dict] = []
    para: list[str] = []
    quote: list[str] = []
    list_items: list[str] = []
    list_ordered: bool | None = None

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

    for raw in lines:
        stripped = raw.strip()
        if not stripped or stripped == "---":
            end_blocks()
            continue

        m3 = RE_OTHER_H3.match(raw)
        if m3 and not RE_PRACTICE_H3.match(raw):
            end_blocks()
            out.append({"type": "h3", "text": m3.group(1).strip()})
            continue

        if RE_QUOTE.match(raw):
            flush_para()
            flush_list()
            quote.append(RE_QUOTE.match(raw).group(1))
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
            continue

        flush_quote()
        flush_list()
        para.append(stripped)

    end_blocks()
    return out


def extract_leading_goal(lines: list[str]) -> tuple[str, list[str]]:
    if not lines:
        return "", lines
    # skip blanks / ---
    i = 0
    while i < len(lines) and (not lines[i].strip() or lines[i].strip() == "---"):
        i += 1
    if i >= len(lines) or not RE_GOAL.match(lines[i]):
        return "", lines[i:]
    parts = [RE_GOAL.match(lines[i]).group(2).strip()]
    i += 1
    while i < len(lines) and RE_QUOTE.match(lines[i]) and not RE_GOAL.match(lines[i]):
        parts.append(RE_QUOTE.match(lines[i]).group(1).strip())
        i += 1
    while i < len(lines) and (not lines[i].strip() or lines[i].strip() == "---"):
        i += 1
    goal = re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip()
    return goal, lines[i:]


def parse_day_file(path: Path) -> dict | None:
    lines = path.read_text(encoding="utf-8").splitlines()

    day_num: int | None = None
    day_title = ""
    day_goal = ""
    sections: list[dict] = []

    # active containers
    block: dict | None = None
    practice: dict | None = None
    item: dict | None = None
    other: dict | None = None
    buf: list[str] = []

    def flush_buf_into(target: dict | None) -> None:
        nonlocal buf
        if target is None:
            buf = []
            return
        goal, rest = extract_leading_goal(buf)
        if goal and not target.get("goal"):
            target["goal"] = goal
        body = parse_body(rest)
        if target.get("kind") in ("task", "situation"):
            target["body"] = body
        else:
            target["body"] = target.get("body", []) + body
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
                "body": [],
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
                "body": [],
                "items": [],
            }
            buf = []
            i += 1
            continue

        m = RE_TASK_H4.match(line) or RE_SITUATION_H4.match(line)
        if m:
            kind = "task" if RE_TASK_H4.match(line) else "situation"
            # цель практики могла сидеть в buf до первого задания
            if practice is not None and item is None and buf:
                flush_buf_into(practice)
            close_item()
            item = {
                "kind": kind,
                "number": int(m.group(1)),
                "title": m.group(2).strip(),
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


def main() -> int:
    days = []
    for num in range(1, 15):
        path = COURSE / f"День {num}.md"
        if not path.exists():
            print(f"[!] Нет {path.name}", file=sys.stderr)
            continue
        parsed = parse_day_file(path)
        if parsed is None:
            print(f"[!] Не разобран {path.name}", file=sys.stderr)
            continue
        days.append(parsed)
        kinds = {}
        for s in parsed["sections"]:
            kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
        print(f"[ok] День {num}: {kinds}")

    out = ROOT / "data.js"
    out.write_text(
        "window.COURSE_DATA = "
        + json.dumps({"course": "Верни себе себя", "days": days}, ensure_ascii=False, indent=2)
        + ";\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"[ok] {out.name}: {len(days)} дней")
    return 0 if len(days) == 14 else 1


if __name__ == "__main__":
    raise SystemExit(main())
