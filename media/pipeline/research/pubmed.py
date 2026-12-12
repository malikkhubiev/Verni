"""Scientific search: Europe PMC first (open), NCBI E-utils fallback."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import requests

UA = {"User-Agent": "MalikMediaBot/0.1 (https://malik-khubiev.ru/; research)"}
EUROPE_PMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

DEFAULT_QUERIES = [
    "AUTH:Sheldon self-concordance",
    "self-concordant goal selection becoming oneself",
    "autonomous controlled motivation well-being goals",
    "introjected regulation well-being",
]


def _from_europe_pmc(query: str, page_size: int = 5) -> list[dict[str, Any]]:
    r = requests.get(
        EUROPE_PMC,
        params={"query": query, "format": "json", "pageSize": page_size},
        headers=UA,
        timeout=20,
    )
    r.raise_for_status()
    data = r.json()
    out: list[dict[str, Any]] = []
    for hit in data.get("resultList", {}).get("result", []) or []:
        pmid = hit.get("pmid") or hit.get("id")
        if not pmid:
            continue
        authors = hit.get("authorString") or ""
        out.append(
            {
                "pmid": str(pmid),
                "title": hit.get("title") or "",
                "authors": authors[:120],
                "journal": hit.get("journalTitle") or "",
                "year": str(hit.get("pubYear") or ""),
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
                if hit.get("pmid")
                else hit.get("fullTextUrlList", {}).get("fullTextUrl", [{}])[0].get("url", ""),
                "query": query,
                "source": "europepmc",
            }
        )
    return out


def _from_ncbi(query: str, retmax: int = 5) -> list[dict[str, Any]]:
    params = {
        "db": "pubmed",
        "retmode": "json",
        "retmax": str(retmax),
        "sort": "relevance",
        "term": query,
        "tool": "malik_media",
        "email": "media@malik-khubiev.ru",
    }
    r = requests.get(f"{EUTILS}/esearch.fcgi?{urlencode(params)}", headers=UA, timeout=20)
    r.raise_for_status()
    if "json" not in (r.headers.get("content-type") or "") and r.text.lstrip()[:1] != "{":
        raise RuntimeError("NCBI blocked or returned non-JSON")
    ids = r.json().get("esearchresult", {}).get("idlist", [])
    if not ids:
        return []
    sum_params = {
        "db": "pubmed",
        "retmode": "json",
        "id": ",".join(ids),
        "tool": "malik_media",
        "email": "media@malik-khubiev.ru",
    }
    s = requests.get(f"{EUTILS}/esummary.fcgi?{urlencode(sum_params)}", headers=UA, timeout=20)
    s.raise_for_status()
    result = s.json().get("result", {})
    papers: list[dict[str, Any]] = []
    for pmid in ids:
        meta = result.get(pmid) or {}
        if not isinstance(meta, dict) or meta.get("error"):
            continue
        authors = meta.get("authors") or []
        author_str = ", ".join(a.get("name", "") for a in authors[:3])
        if len(authors) > 3:
            author_str += " et al."
        papers.append(
            {
                "pmid": pmid,
                "title": meta.get("title", ""),
                "authors": author_str,
                "journal": meta.get("fulljournalname") or meta.get("source", ""),
                "year": (meta.get("pubdate") or "")[:4],
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                "query": query,
                "source": "ncbi",
            }
        )
    return papers


def search_pubmed(queries: list[str] | None = None, retmax: int = 5) -> list[dict[str, Any]]:
    queries = queries or DEFAULT_QUERIES
    papers: list[dict[str, Any]] = []
    seen: set[str] = set()
    errors: list[str] = []

    for q in queries:
        batch: list[dict[str, Any]] = []
        try:
            batch = _from_europe_pmc(q, page_size=retmax)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"europepmc:{exc}")
            try:
                batch = _from_ncbi(q, retmax=retmax)
            except Exception as exc2:  # noqa: BLE001
                errors.append(f"ncbi:{exc2}")
                continue
        for p in batch:
            pmid = str(p.get("pmid") or "")
            if not pmid or pmid in seen:
                continue
            seen.add(pmid)
            papers.append(p)

    if errors and not papers:
        raise RuntimeError("; ".join(errors[:3]))
    return papers
