"""Search woman.ru for women's pain language (source only, never a publish target)."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote_plus, unquote

import requests
from bs4 import BeautifulSoup

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

DEFAULT_QUERIES = [
    "живу не свою жизнь",
    "устала себя заставлять",
    "ничего не хочется потеряла себя",
    "не знаю чего хочу",
]


def _extract_uddg(href: str) -> str:
    if "uddg=" in href:
        part = href.split("uddg=", 1)[1]
        part = part.split("&", 1)[0]
        return unquote(part)
    return href


def _bing_site(query: str, limit: int = 5) -> list[dict[str, str]]:
    q = f"site:woman.ru {query}"
    r = requests.get(
        "https://www.bing.com/search",
        params={"q": q},
        headers=UA,
        timeout=25,
    )
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out: list[dict[str, str]] = []
    for a in soup.select("li.b_algo h2 a"):
        href = a.get("href") or ""
        title = a.get_text(" ", strip=True)
        if "woman.ru" not in href:
            continue
        out.append({"title": title, "url": href, "query": query})
        if len(out) >= limit:
            break
    return out


def _ddg_site(query: str, limit: int = 5) -> list[dict[str, str]]:
    q = quote_plus(f"site:woman.ru {query}")
    r = requests.get(
        f"https://html.duckduckgo.com/html/?q={q}",
        headers=UA,
        timeout=25,
    )
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out: list[dict[str, str]] = []
    for a in soup.select("a.result__a"):
        href = _extract_uddg(a.get("href") or "")
        title = a.get_text(" ", strip=True)
        if "woman.ru" not in href:
            continue
        out.append({"title": title, "url": href, "query": query})
        if len(out) >= limit:
            break
    return out


def _fetch_snippet(url: str, max_chars: int = 500) -> str:
    try:
        r = requests.get(url, headers=UA, timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
        return text[:max_chars]
    except Exception as exc:  # noqa: BLE001
        return f"[fetch failed: {exc}]"


def search_woman_ru(
    queries: list[str] | None = None,
    per_query: int = 3,
    fetch_bodies: bool = True,
) -> list[dict[str, Any]]:
    queries = queries or DEFAULT_QUERIES
    seen: set[str] = set()
    results: list[dict[str, Any]] = []
    for q in queries:
        hits: list[dict[str, str]] = []
        try:
            hits = _bing_site(q, limit=per_query)
        except Exception:
            hits = []
        if not hits:
            try:
                hits = _ddg_site(q, limit=per_query)
            except Exception:
                hits = []
        for hit in hits:
            url = hit["url"]
            if url in seen:
                continue
            seen.add(url)
            item: dict[str, Any] = dict(hit)
            if fetch_bodies:
                item["snippet"] = _fetch_snippet(url)
            results.append(item)
    return results
