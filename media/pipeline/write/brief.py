"""Build a day brief from research JSON for the writing agent / human."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def pick_theme(research: dict[str, Any]) -> dict[str, str]:
    """Heuristic: strongest recurring Russian pain + matching science."""
    woman = research.get("woman_ru") or []
    reddit = [r for r in (research.get("reddit") or []) if not r.get("error")]
    pubmed = research.get("pubmed") or []

    # Prefer woman.ru titles containing core nerves
    # Priority phrases first (strongest product fit), then generic scoring
    priority = ["не свою жизнь", "не свою", "заставл", "не знаю чего", "потерял", "ничего не хоч"]
    scored: list[tuple[int, dict[str, Any]]] = []
    for item in woman:
        title = (item.get("title") or "").lower()
        score = 0
        for i, n in enumerate(priority):
            if n in title:
                score = max(score, 100 - i)
        scored.append((score, item))
    scored.sort(key=lambda x: -x[0])
    top_w = scored[0][1] if scored else {}

    top_r = reddit[0] if reddit else {}
    # Prefer Sheldon / self-concordance papers when present
    top_p = None
    for p in pubmed:
        t = (p.get("title") or "").lower()
        if "concordance" in t or "becoming oneself" in t or "autonomous" in t:
            top_p = p
            break
    if top_p is None and pubmed:
        top_p = pubmed[0]

    theme = "Живу не свою жизнь: когда всё «правильно», а внутри пусто"
    if top_w.get("title"):
        theme = top_w["title"].split("—")[0].split("|")[0].strip()
        theme = theme[:120]

    return {
        "theme": theme,
        "pain_ru": top_w.get("title") or theme,
        "pain_ru_url": top_w.get("url") or "",
        "pain_en": top_r.get("title") or "",
        "pain_en_url": top_r.get("url") or "",
        "science_title": (top_p or {}).get("title") or "",
        "science_url": (top_p or {}).get("url") or "",
        "science_cite": (
            f"{(top_p or {}).get('authors', '')}. {(top_p or {}).get('title', '')} "
            f"({(top_p or {}).get('year', '')})"
            if top_p
            else ""
        ),
    }


def render_brief_md(day: str, research: dict[str, Any], theme: dict[str, str]) -> str:
    woman_n = len(research.get("woman_ru") or [])
    reddit_n = len([r for r in (research.get("reddit") or []) if not r.get("error")])
    pubmed_n = len(research.get("pubmed") or [])
    lines = [
        f"# Brief {day}",
        "",
        f"**Тема дня:** {theme['theme']}",
        "",
        "## Сигналы",
        f"- woman.ru hits: {woman_n}",
        f"- reddit hits: {reddit_n}",
        f"- pubmed papers: {pubmed_n}",
        "",
        "## Опора",
        f"- RU pain: {theme['pain_ru']}",
        f"  {theme['pain_ru_url']}",
        f"- EN pain: {theme['pain_en']}",
        f"  {theme['pain_en_url']}",
        f"- Science: {theme['science_cite']}",
        f"  {theme['science_url']}",
        "",
        "## Задача автору/агенту",
        "Написать 3 самостоятельных текста (Дзен / VC / сайт) по `media/knowledge/voice.md`.",
        "Якорь: Малик Хубиев · Тренировки для обретения свободы · «Верни себе себя».",
        "Без диагнозов, без эзотерики, без рекламной монетизации.",
        "",
    ]
    return "\n".join(lines)


def write_brief(run_dir: Path, research: dict[str, Any]) -> dict[str, str]:
    day = run_dir.name
    theme = pick_theme(research)
    brief = render_brief_md(day, research, theme)
    (run_dir / "brief.md").write_text(brief, encoding="utf-8")
    (run_dir / "theme.json").write_text(
        json.dumps(theme, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return theme
