"""
Стратегия → оперативный уровень.

Берёт названия дней и цели из Дни.md и точечно обновляет
только эти поля в Содержание.md. Блоки, практику и завершение не трогает.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from course_parse import (
    RE_DAY_H2,
    RE_GOAL_DAY,
    RE_QUOTE_CONT,
    parse_days_md,
    politburo_dir,
    replace_quote_goal,
)


def apply_days_to_toc(toc_text: str, days: list[dict]) -> tuple[str, list[str]]:
    by_num = {d["day"]: d for d in days}
    lines = toc_text.splitlines()
    log: list[str] = []
    i = 0
    seen: set[int] = set()

    while i < len(lines):
        m = RE_DAY_H2.match(lines[i])
        if not m:
            i += 1
            continue

        num = int(m.group(1))
        old_title = m.group(2).strip()
        src = by_num.get(num)
        if src is None:
            log.append(f"[!] День {num}: есть в Содержание.md, нет в Дни.md — пропуск")
            i += 1
            continue

        seen.add(num)
        new_title = src["title"]
        new_goal = src["goal"]

        if old_title != new_title:
            lines[i] = f"## День {num}. {new_title}"
            log.append(f"[~] День {num}: название «{old_title}» → «{new_title}»")

        i += 1
        # ищем цель дня в пределах секции
        while i < len(lines) and not RE_DAY_H2.match(lines[i]):
            mg = RE_GOAL_DAY.match(lines[i])
            if mg:
                old_goal_parts = [mg.group(1).strip()]
                j = i + 1
                while j < len(lines) and RE_QUOTE_CONT.match(lines[j]) and not re.match(
                    r"^>\s*\*\*Цель\s+", lines[j]
                ):
                    old_goal_parts.append(RE_QUOTE_CONT.match(lines[j]).group(1).strip())
                    j += 1
                old_goal = re.sub(r"\s+", " ", " ".join(p for p in old_goal_parts if p)).strip()
                if new_goal and old_goal != new_goal:
                    i = replace_quote_goal(lines, i, "Цель дня", new_goal)
                    log.append(f"[~] День {num}: обновлена цель дня")
                else:
                    i = j
                break
            i += 1
        else:
            if new_goal:
                # цель не найдена — вставим сразу после заголовка дня
                # найти индекс заголовка
                for k in range(len(lines)):
                    mk = RE_DAY_H2.match(lines[k])
                    if mk and int(mk.group(1)) == num:
                        insert_at = k + 1
                        while insert_at < len(lines) and not lines[insert_at].strip():
                            insert_at += 1
                        block = ["", f"> **Цель дня:** {new_goal}", ""]
                        lines[insert_at:insert_at] = block
                        log.append(f"[+] День {num}: вставлена цель дня")
                        i = insert_at + len(block)
                        break

    missing = sorted(set(by_num) - seen)
    for num in missing:
        log.append(f"[!] День {num}: есть в Дни.md, нет в Содержание.md")

    return "\n".join(lines) + ("\n" if toc_text.endswith("\n") or not toc_text else ""), log


def main() -> int:
    root = politburo_dir()
    days_path = root / "Дни.md"
    toc_path = root / "Содержание.md"

    if not days_path.exists():
        print(f"[!] Нет файла {days_path}", file=sys.stderr)
        return 1
    if not toc_path.exists():
        print(f"[!] Нет файла {toc_path}", file=sys.stderr)
        return 1

    days = parse_days_md(days_path.read_text(encoding="utf-8"))
    if not days:
        print("[!] В Дни.md не найдено ни одного дня", file=sys.stderr)
        return 1

    # проверка единообразия
    nums = [d["day"] for d in days]
    if nums != list(range(1, len(nums) + 1)) and nums != list(range(1, 15)):
        print(f"[!] Нумерация дней в Дни.md: {nums}", file=sys.stderr)
    empty_goals = [d["day"] for d in days if not d["goal"]]
    if empty_goals:
        print(f"[!] Пустые цели у дней: {empty_goals}", file=sys.stderr)
    empty_titles = [d["day"] for d in days if not d["title"]]
    if empty_titles:
        print(f"[!] Пустые названия у дней: {empty_titles}", file=sys.stderr)
        return 1

    toc_text = toc_path.read_text(encoding="utf-8")
    new_toc, log = apply_days_to_toc(toc_text, days)
    toc_path.write_text(new_toc, encoding="utf-8", newline="\n")

    if log:
        for line in log:
            print(line)
    else:
        print("[ok] Содержание.md уже совпадает с Дни.md")
    print(f"[ok] sync_days_to_toc: {len(days)} дней → {toc_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
