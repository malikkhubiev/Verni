"""
Оперативный → тактический уровень.

Берёт структуру из Содержание.md и точечно обновляет в файлах
course/День N.md только заголовки и цели (день, блоки, практика,
задания/ситуации, поля завершения). Тела блоков не переписывает.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from course_parse import (
    RE_BLOCK_H2,
    RE_COMPLETION_H2,
    RE_DAY_H1,
    RE_GOAL_BLOCK,
    RE_GOAL_DAY,
    RE_GOAL_PRACTICE,
    RE_PRACTICE_H3,
    RE_QUOTE_CONT,
    RE_SITUATION_H4,
    RE_TASK_H4,
    day_path,
    parse_toc_md,
    politburo_dir,
    replace_quote_goal,
)


def _old_quote_goal(lines: list[str], start: int) -> tuple[str, int]:
    m = re.match(r"^>\s*\*\*Цель[^:]*:\*\*\s*(.*)$", lines[start])
    parts = [m.group(1).strip()] if m else []
    j = start + 1
    while j < len(lines) and RE_QUOTE_CONT.match(lines[j]) and not re.match(
        r"^>\s*\*\*Цель\s+", lines[j]
    ):
        parts.append(RE_QUOTE_CONT.match(lines[j]).group(1).strip())
        j += 1
    return re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip(), j


def apply_toc_to_day(day_text: str, toc_day: dict) -> tuple[str, list[str]]:
    lines = day_text.splitlines()
    log: list[str] = []
    num = toc_day["day"]

    blocks_by_n = {b["number"]: b for b in toc_day["blocks"]}
    practices_by_n = {p["number"]: p for p in toc_day["practices"]}
    # задания/ситуации — по номеру внутри текущей практики
    seen_blocks: set[int] = set()
    seen_practices: set[int] = set()

    i = 0
    current_practice_num: int | None = None

    while i < len(lines):
        line = lines[i]

        m = RE_DAY_H1.match(line)
        if m:
            old = m.group(2).strip()
            new = toc_day["title"]
            if old != new:
                lines[i] = f"# День {num}. {new}"
                log.append(f"  [~] H1: «{old}» → «{new}»")
            i += 1
            continue

        m = RE_GOAL_DAY.match(line)
        if m:
            old, _ = _old_quote_goal(lines, i)
            new = toc_day["goal"]
            if new and old != new:
                i = replace_quote_goal(lines, i, "Цель дня", new)
                log.append("  [~] цель дня")
            else:
                _, i = _old_quote_goal(lines, i)
            continue

        m = RE_BLOCK_H2.match(line)
        if m:
            bnum = int(m.group(1))
            old_title = m.group(2).strip()
            src = blocks_by_n.get(bnum)
            seen_blocks.add(bnum)
            if src is None:
                log.append(f"  [!] Блок {bnum} есть в дне, нет в Содержание.md")
                i += 1
                continue
            if old_title != src["title"]:
                lines[i] = f"## Блок {bnum}. {src['title']}"
                log.append(f"  [~] Блок {bnum}: «{old_title}» → «{src['title']}»")
            i += 1
            # цель блока — ближайшая цитата после заголовка (пропуская пустые/---)
            j = i
            while j < len(lines) and (not lines[j].strip() or lines[j].strip() == "---"):
                j += 1
            if j < len(lines) and RE_GOAL_BLOCK.match(lines[j]):
                old_g, _ = _old_quote_goal(lines, j)
                if src["goal"] and old_g != src["goal"]:
                    i = replace_quote_goal(lines, j, "Цель блока", src["goal"])
                    log.append(f"  [~] цель блока {bnum}")
                else:
                    _, i = _old_quote_goal(lines, j)
            continue

        m = RE_PRACTICE_H3.match(line)
        if m:
            pnum = int(m.group(1))
            old_title = m.group(2).strip()
            src = practices_by_n.get(pnum)
            current_practice_num = pnum
            seen_practices.add(pnum)
            if src is None:
                log.append(f"  [!] Практика {pnum} есть в дне, нет в Содержание.md")
                i += 1
                continue
            if old_title != src["title"]:
                lines[i] = f"### Практика дня {pnum}. {src['title']}"
                log.append(f"  [~] Практика {pnum}: «{old_title}» → «{src['title']}»")
            i += 1
            j = i
            while j < len(lines) and (not lines[j].strip() or lines[j].strip() == "---"):
                j += 1
            if j < len(lines) and RE_GOAL_PRACTICE.match(lines[j]):
                old_g, _ = _old_quote_goal(lines, j)
                if src["goal"] and old_g != src["goal"]:
                    replace_quote_goal(lines, j, "Цель практики", src["goal"])
                    log.append(f"  [~] цель практики {pnum}")
            continue

        m = RE_TASK_H4.match(line)
        if m and current_practice_num is not None:
            tnum = int(m.group(1))
            old_title = m.group(2).strip()
            src_p = practices_by_n.get(current_practice_num)
            tasks = {t["number"]: t for t in (src_p["tasks"] if src_p else [])}
            src_t = tasks.get(tnum)
            if src_t and old_title != src_t["title"]:
                lines[i] = f"#### Задание {tnum}. {src_t['title']}"
                log.append(f"  [~] Задание {tnum}: «{old_title}» → «{src_t['title']}»")
            elif src_t is None and src_p is not None and src_p["tasks"]:
                log.append(f"  [!] Задание {tnum} есть в дне, нет в Содержание.md")
            i += 1
            continue

        m = RE_SITUATION_H4.match(line)
        if m and current_practice_num is not None:
            snum = int(m.group(1))
            old_title = m.group(2).strip()
            src_p = practices_by_n.get(current_practice_num)
            situations = {s["number"]: s for s in (src_p["situations"] if src_p else [])}
            src_s = situations.get(snum)
            if src_s and old_title != src_s["title"]:
                lines[i] = f"#### Ситуация {snum}. {src_s['title']}"
                log.append(f"  [~] Ситуация {snum}: «{old_title}» → «{src_s['title']}»")
            elif src_s is None and src_p is not None and src_p["situations"]:
                log.append(f"  [!] Ситуация {snum} есть в дне, нет в Содержание.md")
            i += 1
            continue

        if RE_COMPLETION_H2.match(line):
            current_practice_num = None
            # точечно обновить три поля, если они есть в содержании
            i += 1
            while i < len(lines):
                if lines[i].startswith("#"):
                    break
                for key, label, prefix in (
                    ("completion_main", "Главная мысль дня", "**Главная мысль дня:**"),
                    ("completion_result", "Результат практики", "**Результат практики:**"),
                    ("completion_next", "Следующий шаг", "**Следующий шаг:**"),
                ):
                    val = toc_day.get(key) or ""
                    if not val:
                        continue
                    if lines[i].startswith(prefix):
                        old = lines[i][len(prefix) :].strip()
                        if old != val:
                            lines[i] = f"{prefix} {val}"
                            log.append(f"  [~] {label}")
                i += 1
            continue

        i += 1

    for bnum in sorted(blocks_by_n):
        if bnum not in seen_blocks:
            log.append(f"  [!] Блок {bnum} есть в Содержание.md, нет в дне")
    for pnum in sorted(practices_by_n):
        if pnum not in seen_practices:
            log.append(f"  [!] Практика {pnum} есть в Содержание.md, нет в дне")

    ending = "\n" if day_text.endswith("\n") else ""
    return "\n".join(lines) + ending, log


def main() -> int:
    root = politburo_dir()
    toc_path = root / "Содержание.md"
    if not toc_path.exists():
        print(f"[!] Нет файла {toc_path}", file=sys.stderr)
        return 1

    toc_days = parse_toc_md(toc_path.read_text(encoding="utf-8"))
    if not toc_days:
        print("[!] Содержание.md пустое или не разобрано", file=sys.stderr)
        return 1

    changed = 0
    for toc_day in toc_days:
        num = toc_day["day"]
        path = day_path(num)
        if not path.exists():
            print(f"[!] Нет файла {path.name}")
            continue
        text = path.read_text(encoding="utf-8")
        new_text, log = apply_toc_to_day(text, toc_day)
        if log:
            print(f"День {num}:")
            for line in log:
                print(line)
        if new_text != text:
            path.write_text(new_text, encoding="utf-8", newline="\n")
            changed += 1
        elif not log:
            print(f"[ok] День {num}: без изменений")

    print(f"[ok] sync_toc_to_days: обновлено файлов: {changed}/{len(toc_days)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
