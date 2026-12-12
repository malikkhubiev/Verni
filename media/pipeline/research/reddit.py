"""Reddit language source. Local JSON often 403 — agent WebFetch is the reliable path."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote_plus

import requests

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

DEFAULT_QUERIES = [
    "living someone else's life",
    "I force myself to",
    "don't know what I want",
    "tired of pushing myself",
]

SUBS = ["TwoXChromosomes", "AskWomen", "Life", "women"]


def search_reddit(
    queries: list[str] | None = None,
    limit_per_query: int = 5,
) -> list[dict[str, Any]]:
    queries = queries or DEFAULT_QUERIES
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    for q in queries:
        url = (
            "https://www.reddit.com/search.json?"
            + f"q={quote_plus(q)}&sort=relevance&t=year&limit={limit_per_query}"
        )
        try:
            r = requests.get(url, headers=UA, timeout=20)
            if r.status_code == 403:
                out.append(
                    {
                        "error": "reddit_403_use_agent_websearch",
                        "query": q,
                        "hint": "В Cursor: WebSearch/WebFetch по query и допиши research.json",
                    }
                )
                continue
            r.raise_for_status()
            children = r.json().get("data", {}).get("children", [])
        except Exception as exc:  # noqa: BLE001
            out.append({"error": str(exc), "query": q})
            continue

        for child in children:
            data = child.get("data") or {}
            permalink = data.get("permalink") or ""
            if not permalink or permalink in seen:
                continue
            sub = data.get("subreddit", "")
            item = {
                "title": data.get("title") or "",
                "subreddit": sub,
                "score": int(data.get("score") or 0),
                "url": f"https://www.reddit.com{permalink}",
                "snippet": (data.get("selftext") or "")[:400],
                "query": q,
                "preferred_sub": sub in SUBS,
            }
            seen.add(permalink)
            out.append(item)

    real = [x for x in out if not x.get("error")]
    real.sort(key=lambda x: (not x.get("preferred_sub", False), -int(x.get("score") or 0)))
    errors = [x for x in out if x.get("error")]
    return real + errors
