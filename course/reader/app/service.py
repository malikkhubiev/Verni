from __future__ import annotations

import shutil
from copy import deepcopy
from typing import Any

from .io_derived import write_derived
from .parse import load_course, parse_body
from .paths import (
    COURSE_DIR,
    COURSE_TITLE,
    PHILOSOPHY_DEFAULTS,
    SKILLS_MD,
    SKILLSET_MD,
    day_path,
    find_day_files,
)
from .publish import schedule_publish
from .write_day import write_day_file

_PHILOSOPHY_PATHS = {
    "skills": SKILLS_MD,
    "skillset": SKILLSET_MD,
}


def _set_body(obj: dict[str, Any], body_md: str) -> None:
    obj["body_md"] = body_md.strip()
    obj["body"] = parse_body(obj["body_md"].splitlines())


def _set_part(obj: dict[str, Any], key: str, md: str) -> None:
    text = (md or "").strip()
    obj[f"{key}_md"] = text
    obj[key] = parse_body(text.splitlines()) if text else []


class CourseService:
    def __init__(self) -> None:
        self.course: dict[str, Any] = {"course": COURSE_TITLE, "days": []}
        self.reload()

    def reload(self) -> dict[str, Any]:
        self.course = load_course(find_day_files(), COURSE_TITLE)
        return self.course

    def get_course(self) -> dict[str, Any]:
        return self.course

    def migrate(self) -> dict[str, Any]:
        self.reload()
        write_derived(self.course["days"])
        self.ensure_philosophy_files()
        return self.course

    def ensure_philosophy_files(self) -> None:
        for key, path in _PHILOSOPHY_PATHS.items():
            if path.exists():
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                PHILOSOPHY_DEFAULTS.get(key, ""), encoding="utf-8", newline="\n"
            )

    def get_philosophy(self) -> dict[str, str]:
        self.ensure_philosophy_files()
        return {
            key: path.read_text(encoding="utf-8")
            for key, path in _PHILOSOPHY_PATHS.items()
        }

    def update_philosophy(self, key: str, body_md: str) -> dict[str, str]:
        if key not in _PHILOSOPHY_PATHS:
            raise KeyError(f"Неизвестный раздел философии: {key}")
        path = _PHILOSOPHY_PATHS[key]
        path.parent.mkdir(parents=True, exist_ok=True)
        text = body_md.replace("\r\n", "\n")
        if text and not text.endswith("\n"):
            text += "\n"
        path.write_text(text, encoding="utf-8", newline="\n")
        schedule_publish()
        return self.get_philosophy()

    def _day(self, num: int) -> dict[str, Any]:
        for day in self.course["days"]:
            if day["day"] == num:
                return day
        raise KeyError(f"День {num} не найден")

    def _save_day(self, day: dict[str, Any]) -> None:
        write_day_file(day_path(day["day"]), day)
        write_derived(self.course["days"])
        schedule_publish()

    def reorder_days(self, order: list[int]) -> dict[str, Any]:
        """Переставить дни: `order` — текущие номера в желаемом порядке; затем 1..N."""
        by_num = {day["day"]: day for day in self.course["days"]}
        if not order:
            raise ValueError("Пустой порядок дней")
        if len(order) != len(by_num) or len(set(order)) != len(order):
            raise ValueError("Порядок должен содержать каждый день ровно один раз")
        missing = [n for n in order if n not in by_num]
        if missing:
            raise KeyError(f"День {missing[0]} не найден")

        old_paths = [day_path(n) for n in by_num]
        new_days: list[dict[str, Any]] = []
        for new_num, old_num in enumerate(order, start=1):
            day = by_num[old_num]
            day["day"] = new_num
            for sec in day.get("sections") or []:
                if sec.get("kind") == "practice":
                    sec["number"] = new_num
            new_days.append(day)
        self.course["days"] = new_days

        tmp_dir = COURSE_DIR / ".reorder-tmp"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
        tmp_dir.mkdir(parents=True, exist_ok=True)
        try:
            for day in new_days:
                write_day_file(tmp_dir / f"День {day['day']}.md", day)
            for path in old_paths:
                if path.exists():
                    path.unlink()
            for day in new_days:
                shutil.move(str(tmp_dir / f"День {day['day']}.md"), str(day_path(day["day"])))
        finally:
            if tmp_dir.exists():
                shutil.rmtree(tmp_dir, ignore_errors=True)

        write_derived(self.course["days"])
        schedule_publish()
        return self.course

    def update_day(
        self, num: int, *, title: str | None = None, goal: str | None = None
    ) -> dict[str, Any]:
        day = self._day(num)
        if title is not None:
            day["title"] = title.strip()
        if goal is not None:
            day["goal"] = goal.strip()
        self._save_day(day)
        return day

    def _renumber_blocks(self, day: dict[str, Any]) -> None:
        n = 1
        for sec in day["sections"]:
            if sec["kind"] == "block":
                sec["number"] = n
                n += 1

    def _renumber_practice_steps(self, practice: dict[str, Any]) -> None:
        n = 1
        for item in practice.get("items") or []:
            item["kind"] = "step"
            item["number"] = n
            n += 1

    def _insert_block_index(self, day: dict[str, Any]) -> int:
        last = -1
        for i, sec in enumerate(day["sections"]):
            if sec["kind"] == "block":
                last = i
        return last + 1

    def add_block(
        self,
        day_num: int,
        *,
        title: str,
        goal: str = "",
        body_md: str = "",
        summary_md: str = "",
    ) -> dict[str, Any]:
        day = self._day(day_num)
        block = {
            "kind": "block",
            "number": 0,
            "title": title.strip(),
            "goal": goal.strip(),
            "body_md": "",
            "body": [],
            "summary_md": "",
            "summary": [],
        }
        _set_body(block, body_md)
        _set_part(block, "summary", summary_md)
        idx = self._insert_block_index(day)
        day["sections"].insert(idx, block)
        self._renumber_blocks(day)
        self._save_day(day)
        return block

    def update_block(
        self,
        day_num: int,
        block_num: int,
        *,
        title: str | None = None,
        goal: str | None = None,
        body_md: str | None = None,
        summary_md: str | None = None,
    ) -> dict[str, Any]:
        day = self._day(day_num)
        for sec in day["sections"]:
            if sec["kind"] == "block" and sec["number"] == block_num:
                if title is not None:
                    sec["title"] = title.strip()
                if goal is not None:
                    sec["goal"] = goal.strip()
                if body_md is not None:
                    _set_body(sec, body_md)
                if summary_md is not None:
                    _set_part(sec, "summary", summary_md)
                self._save_day(day)
                return sec
        raise KeyError(f"Блок {block_num} не найден в дне {day_num}")

    def delete_block(self, day_num: int, block_num: int) -> None:
        day = self._day(day_num)
        before = len(day["sections"])
        day["sections"] = [
            s
            for s in day["sections"]
            if not (s["kind"] == "block" and s["number"] == block_num)
        ]
        if len(day["sections"]) == before:
            raise KeyError(f"Блок {block_num} не найден в дне {day_num}")
        self._renumber_blocks(day)
        self._save_day(day)

    def _practice(self, day: dict[str, Any]) -> dict[str, Any] | None:
        for sec in day["sections"]:
            if sec["kind"] == "practice":
                return sec
        return None

    def update_practice(
        self,
        day_num: int,
        *,
        title: str | None = None,
        goal: str | None = None,
        body_md: str | None = None,
        summary_md: str | None = None,
    ) -> dict[str, Any]:
        day = self._day(day_num)
        practice = self._practice(day)
        if practice is None:
            raise KeyError(f"Практика не найдена в дне {day_num}")
        if title is not None:
            practice["title"] = title.strip()
        if goal is not None:
            practice["goal"] = goal.strip()
        if body_md is not None:
            _set_body(practice, body_md)
        if summary_md is not None:
            _set_part(practice, "summary", summary_md)
        self._save_day(day)
        return practice

    def _completion(self, day: dict[str, Any]) -> dict[str, Any] | None:
        for sec in day["sections"]:
            if sec["kind"] == "completion":
                return sec
        return None

    def ensure_completion(self, day_num: int) -> dict[str, Any]:
        day = self._day(day_num)
        completion = self._completion(day)
        if completion is not None:
            return completion
        completion = {
            "kind": "completion",
            "title": "Завершение дня",
            "goal": "",
            "body_md": "",
            "body": [],
        }
        day["sections"].append(completion)
        self._save_day(day)
        return completion

    def update_completion(
        self, day_num: int, *, body_md: str | None = None
    ) -> dict[str, Any]:
        day = self._day(day_num)
        completion = self._completion(day)
        if completion is None:
            completion = {
                "kind": "completion",
                "title": "Завершение дня",
                "goal": "",
                "body_md": "",
                "body": [],
            }
            day["sections"].append(completion)
        if body_md is not None:
            _set_body(completion, body_md)
        self._save_day(day)
        return completion

    def ensure_practice(
        self, day_num: int, *, title: str = "Практика", goal: str = ""
    ) -> dict[str, Any]:
        day = self._day(day_num)
        practice = self._practice(day)
        if practice is not None:
            return practice
        practice = {
            "kind": "practice",
            "number": day_num,
            "title": title.strip(),
            "goal": goal.strip(),
            "body_md": "",
            "body": [],
            "summary_md": "",
            "summary": [],
            "items": [],
        }
        idx = len(day["sections"])
        for i, sec in enumerate(day["sections"]):
            if sec["kind"] == "completion":
                idx = i
                break
        day["sections"].insert(idx, practice)
        self._save_day(day)
        return practice

    def add_practice_step(
        self, day_num: int, *, title: str, body_md: str = ""
    ) -> dict[str, Any]:
        """Добавить H4-шаг внутрь практики (не как раздел дня)."""
        day = self._day(day_num)
        practice = self._practice(day)
        if practice is None:
            self.ensure_practice(day_num)
            day = self._day(day_num)
            practice = self._practice(day)
            assert practice is not None
        item = {
            "kind": "step",
            "number": 0,
            "title": title.strip(),
            "body_md": "",
            "body": [],
        }
        _set_body(item, body_md)
        practice.setdefault("items", []).append(item)
        self._renumber_practice_steps(practice)
        self._save_day(day)
        return item

    def update_practice_step(
        self,
        day_num: int,
        item_num: int,
        *,
        title: str | None = None,
        body_md: str | None = None,
    ) -> dict[str, Any]:
        day = self._day(day_num)
        practice = self._practice(day)
        if practice is None:
            raise KeyError(f"Практика не найдена в дне {day_num}")
        for item in practice.get("items") or []:
            if item["number"] == item_num:
                if title is not None:
                    item["title"] = title.strip()
                if body_md is not None:
                    _set_body(item, body_md)
                item["kind"] = "step"
                self._save_day(day)
                return item
        raise KeyError(f"Шаг {item_num} не найден в практике дня {day_num}")

    def delete_practice_step(self, day_num: int, item_num: int) -> None:
        day = self._day(day_num)
        practice = self._practice(day)
        if practice is None:
            raise KeyError(f"Практика не найдена в дне {day_num}")
        before = len(practice.get("items") or [])
        practice["items"] = [
            i for i in practice.get("items") or [] if i["number"] != item_num
        ]
        if len(practice["items"]) == before:
            raise KeyError(f"Шаг {item_num} не найден в практике дня {day_num}")
        self._renumber_practice_steps(practice)
        self._save_day(day)

    def snapshot(self) -> dict[str, Any]:
        return deepcopy(self.course)


service = CourseService()
