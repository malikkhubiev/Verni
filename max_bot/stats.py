"""Статистика проекта → текст для MAX Admin."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

import requests

# Подписи этапов курса (мн. число), если API ещё отдаёт старые женские формы
COURSE_STAGE_LABELS = {
    "access": "Получили доступ",
    "channel": "В канале",
    "day1_start": "Начали первый день",
    "day2": "Перешли ко второму дню",
    "mid": "Прошли промежуточные этапы",
    "finished": "Завершили программу",
}

REPORT_TITLES = {
    "funnel": "Воронка",
    "utm": "UTM",
    "pay": "Платежи",
}


def api_base() -> str:
    return (
        os.environ.get("STATS_API_BASE")
        or os.environ.get("APP_BASE_URL")
        or "http://127.0.0.1:8000"
    ).rstrip("/")


def _get(path: str, params: dict[str, Any] | None = None, timeout: float = 25.0) -> Any:
    url = f"{api_base()}{path}"
    r = requests.get(url, params=params or {}, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _pct_of(n: int, total: int) -> str:
    if not total:
        return "0.0%"
    return f"{100.0 * n / total:.1f}%"


def _now_msk() -> str:
    """Время | Дата, например 22:21 | 01.11.2026"""
    try:
        now = datetime.now(ZoneInfo("Europe/Moscow"))
    except Exception:
        now = datetime.now(timezone.utc)
    return f"{now.strftime('%H:%M')} | {now.strftime('%d.%m.%Y')}"


def _report_header(title: str) -> str:
    return f"{title}\n{_now_msk()}"


def _line_count_pct(label: str, count: int, rate: float | None) -> str:
    value = 0.0 if rate is None else float(rate)
    return f"{label}: {count} | {value * 100:.1f}%"


def _funnel_by_key(funnel: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(s.get("key") or ""): s for s in funnel}


def _step_count_rate(step: dict[str, Any] | None, *, visits: int) -> tuple[int, float]:
    if not step:
        return 0, 0.0
    n = int(step.get("reached_count") or 0)
    rate = step.get("reached_rate")
    if rate is None:
        rate = (n / visits) if visits else 0.0
    return n, float(rate)


def format_landing_funnel(report: dict[str, Any]) -> str:
    totals = report.get("totals") or {}
    funnel = list(totals.get("funnel") or [])
    by_key = _funnel_by_key(funnel)
    visits = int(totals.get("visits") or 0)
    visits_rate = 1.0 if visits else 0.0

    main_keys = [
        ("_visits", "Визиты", visits, visits_rate),
        ("clicked_telegram", "Клик в TG", None, None),
        ("bot_started", "Бот - команда /start", None, None),
        ("show_phone", "Бот - Показать номер", None, None),
        ("payment_started", "Бот - Старт оплаты", None, None),
        ("payment_success", "Бот - Успешная оплата", None, None),
    ]

    lines: list[str] = [_report_header("Воронка"), "", "Основные точки:"]
    for key, label, fixed_n, fixed_rate in main_keys:
        if fixed_n is not None:
            n, rate = fixed_n, fixed_rate
        else:
            n, rate = _step_count_rate(by_key.get(key), visits=visits)
            if key == "clicked_telegram" and key not in by_key:
                n = int(totals.get("clicked_telegram") or 0)
                rate = float(totals.get("click_rate") or 0)
            elif key == "bot_started" and key not in by_key:
                n = int(totals.get("bot_started") or 0)
                rate = float(totals.get("bot_rate") or 0)
            elif key == "show_phone" and key not in by_key:
                n = int(totals.get("show_phone") or 0)
                rate = float(totals.get("show_phone_rate") or 0)
            elif key == "payment_started" and key not in by_key:
                n = int(totals.get("payment_started") or 0)
                rate = float(totals.get("payment_started_rate") or 0)
            elif key == "payment_success" and key not in by_key:
                n = int(totals.get("payment_success") or 0)
                rate = float(totals.get("payment_success_rate") or 0)
        lines.append(f"- {_line_count_pct(label, n, rate)}")

    lines.append("")
    lines.append("Подробно:")

    detail_labels = {
        "_visits": "Визиты",
        "clicked_telegram": "Сайт - Клик в TG",
        "bot_started": "Бот - Команда /start",
        "show_phone": "Бот - Показать номер",
        "payment_started": "Бот - Старт оплаты",
        "payment_success": "Бот - Успешная оплата",
    }

    ordered: list[dict[str, Any]] = []
    if by_key.get("_visits"):
        ordered.append(by_key["_visits"])
    else:
        ordered.append(
            {
                "key": "_visits",
                "label": "Визиты",
                "kind": "root",
                "reached_count": visits,
                "reached_rate": visits_rate,
            }
        )

    for step in funnel:
        key = str(step.get("key") or "")
        kind = step.get("kind") or ""
        if key == "_visits":
            continue
        if kind == "section":
            ordered.append(step)

    for key in ("clicked_telegram", "bot_started", "show_phone", "payment_started", "payment_success"):
        if key in by_key:
            ordered.append(by_key[key])
        else:
            n, rate = 0, 0.0
            if key == "clicked_telegram":
                n, rate = int(totals.get("clicked_telegram") or 0), float(totals.get("click_rate") or 0)
            elif key == "bot_started":
                n, rate = int(totals.get("bot_started") or 0), float(totals.get("bot_rate") or 0)
            elif key == "show_phone":
                n, rate = int(totals.get("show_phone") or 0), float(totals.get("show_phone_rate") or 0)
            elif key == "payment_started":
                n, rate = int(totals.get("payment_started") or 0), float(totals.get("payment_started_rate") or 0)
            elif key == "payment_success":
                n, rate = int(totals.get("payment_success") or 0), float(totals.get("payment_success_rate") or 0)
            ordered.append({"key": key, "reached_count": n, "reached_rate": rate})

    for i, step in enumerate(ordered, 1):
        key = str(step.get("key") or "")
        kind = step.get("kind") or ""
        if key in detail_labels:
            label = detail_labels[key]
        elif kind == "section":
            label = f"Сайт - {step.get('label') or key}"
        else:
            label = str(step.get("label") or key)
        n, rate = _step_count_rate(step, visits=visits)
        if key == "_visits":
            n, rate = visits, visits_rate
        lines.append(f"{i}. {_line_count_pct(label, n, rate)}")

    return "\n".join(lines)


def format_utm_sources(report: dict[str, Any], *, top: int = 12) -> str:
    groups = list(report.get("groups") or [])
    totals = report.get("totals") or {}
    visits = int(totals.get("visits") or 0)
    lines = [
        _report_header("UTM"),
        "",
        f"Визитов: {visits}",
        "",
    ]
    if not groups:
        lines.append("Пока нет разбивки по UTM.")
        return "\n".join(lines)

    lines.append(f"Топ-{min(top, len(groups))} по utm_source / группе:")
    for i, g in enumerate(groups[:top], 1):
        name = g.get("group") or "(пусто)"
        n = int(g.get("visits") or 0)
        click = int(g.get("clicked_telegram") or 0)
        bot = int(g.get("bot_started") or 0)
        phone = int(g.get("show_phone") or 0)
        pay = int(g.get("payment_started") or 0)
        ok = int(g.get("payment_success") or 0)
        share = _pct_of(n, visits)
        lines.append(
            f"{i}. {name}: {n} | {share.rstrip('%')}%\n"
            f"   клик TG {click} | /start {bot} | номер {phone} | старт оплаты {pay} | оплата {ok}"
        )
    if len(groups) > top:
        lines.append(f"\n…ещё {len(groups) - top} источников")
    return "\n".join(lines)


def format_clients_funnel(payload: dict[str, Any]) -> str:
    clients = payload.get("clients") or []
    counts = {"started": 0, "phone": 0, "paid": 0}
    for c in clients:
        stage = c.get("stage") or "started"
        if stage in counts:
            counts[stage] += 1
    total = len(clients)
    lines = [
        _report_header("Бот"),
        "",
        "Основные точки:",
        f"- /start (без номера): {counts['started']} | {_pct_of(counts['started'], total).rstrip('%')}%",
        f"- Номер, без оплаты: {counts['phone']} | {_pct_of(counts['phone'], total).rstrip('%')}%",
        f"- Оплатили: {counts['paid']} | {_pct_of(counts['paid'], total).rstrip('%')}%",
        "",
        "Подробно:",
        f"1. Клиентов в боте: {total} | 100.0%" if total else "1. Клиентов в боте: 0 | 0.0%",
        f"2. /start (без номера): {counts['started']} | {_pct_of(counts['started'], total).rstrip('%')}%",
        f"3. Номер, без оплаты: {counts['phone']} | {_pct_of(counts['phone'], total).rstrip('%')}%",
        f"4. Оплатили: {counts['paid']} | {_pct_of(counts['paid'], total).rstrip('%')}%",
    ]
    return "\n".join(lines)


def format_payments(payload: dict[str, Any]) -> str:
    payments = payload.get("payments") or []
    by_status: dict[str, int] = {}
    for p in payments:
        st = str(p.get("status") or "unknown")
        by_status[st] = by_status.get(st, 0) + 1
    total = int(payload.get("count") or len(payments))
    lines = [
        _report_header("Платежи"),
        "",
        f"В выборке: {total}",
        "",
    ]
    if not by_status:
        lines.append("Платежей пока нет.")
        return "\n".join(lines)
    lines.append("Основные точки:")
    for st, n in sorted(by_status.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"- {st}: {n} | {_pct_of(n, total).rstrip('%')}%")
    lines.append("")
    lines.append("Подробно:")
    for i, (st, n) in enumerate(sorted(by_status.items(), key=lambda x: (-x[1], x[0])), 1):
        lines.append(f"{i}. {st}: {n} | {_pct_of(n, total).rstrip('%')}%")
    return "\n".join(lines)


def format_course_funnel(payload: dict[str, Any]) -> str:
    stages = list(payload.get("stages") or [])
    access_n = int(payload.get("denominator_access") or 0)

    def label_for(stage: dict[str, Any]) -> str:
        key = str(stage.get("key") or "")
        return COURSE_STAGE_LABELS.get(key) or str(stage.get("label") or key)

    def count_rate(stage: dict[str, Any]) -> tuple[int, float]:
        n = int(stage.get("count") or stage.get("absolute") or 0)
        pct = stage.get("pct_of_access")
        if pct is None:
            rate = (n / access_n) if access_n else 0.0
        else:
            rate = float(pct) / 100.0
        return n, rate

    lines: list[str] = [_report_header("Прохождение курса"), "", "Путь участницы:"]
    if not stages:
        lines.append("- Нет данных")
        return "\n".join(lines)

    for stage in stages:
        n, rate = count_rate(stage)
        lines.append(f"- {_line_count_pct(label_for(stage), n, rate)}")

    return "\n".join(lines)


def fetch_command(kind: str) -> str:
    kind = (kind or "funnel").strip().lower()

    if kind in {"funnel", "воронка", "landing"}:
        data = _get(
            "/api/behavior/stats",
            {"group_by": "none", "include_visits": "false", "limit": 1},
        )
        return format_landing_funnel(data)

    if kind in {"utm", "sources", "источники"}:
        by_source = _get(
            "/api/behavior/stats",
            {"group_by": "utm_source", "include_visits": "false", "limit": 1},
        )
        return format_utm_sources(by_source)

    if kind in {"pay", "payments", "платежи"}:
        return format_payments(_get("/api/payments", {"limit": 200}))

    raise ValueError(f"Неизвестная команда статистики: {kind}")
