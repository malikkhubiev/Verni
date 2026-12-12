#!/usr/bin/env python3
"""Morning research run for the media network.

Usage (from repo root):
  python media/pipeline/daily_run.py
  python media/pipeline/daily_run.py --date 2026-12-10
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "pipeline"))

from research.pubmed import search_pubmed  # noqa: E402
from research.reddit import search_reddit  # noqa: E402
from research.woman_ru import search_woman_ru  # noqa: E402
from write.brief import write_brief  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Media daily research run")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--skip-woman", action="store_true")
    parser.add_argument("--skip-reddit", action="store_true")
    parser.add_argument("--skip-pubmed", action="store_true")
    parser.add_argument(
        "--keep-existing",
        action="store_true",
        help="If research.json already has hits, do not wipe; only fill empty sources",
    )
    args = parser.parse_args()

    run_dir = ROOT / "runs" / args.date
    run_dir.mkdir(parents=True, exist_ok=True)
    outbox = ROOT / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)

    print(f"[media] run {args.date} -> {run_dir}")

    existing_path = run_dir / "research.json"
    research: dict = {"date": args.date, "woman_ru": [], "reddit": [], "pubmed": []}
    if args.keep_existing and existing_path.exists():
        try:
            research = json.loads(existing_path.read_text(encoding="utf-8"))
            research.setdefault("date", args.date)
            research.setdefault("woman_ru", [])
            research.setdefault("reddit", [])
            research.setdefault("pubmed", [])
            print("[media] loaded existing research.json")
        except Exception as exc:  # noqa: BLE001
            print(f"[media] keep-existing load failed: {exc}")

    if not args.skip_woman and not (args.keep_existing and research.get("woman_ru")):
        print("[media] woman.ru ...")
        try:
            research["woman_ru"] = search_woman_ru()
            print(f"  {len(research['woman_ru'])} hits")
            if not research["woman_ru"]:
                print("  hint: local search empty; agent should WebSearch site:woman.ru")
        except Exception as exc:  # noqa: BLE001
            research["woman_ru_error"] = str(exc)
            print(f"  ERROR: {exc}")

    if not args.skip_reddit and not (
        args.keep_existing
        and any(not r.get("error") for r in (research.get("reddit") or []))
    ):
        print("[media] reddit ...")
        try:
            research["reddit"] = search_reddit()
            ok = [r for r in research["reddit"] if not r.get("error")]
            print(f"  {len(ok)} hits")
            if not ok:
                print("  hint: local Reddit often 403; agent should WebSearch and write research.json")
        except Exception as exc:  # noqa: BLE001
            research["reddit_error"] = str(exc)
            print(f"  ERROR: {exc}")

    if not args.skip_pubmed and not (args.keep_existing and research.get("pubmed")):
        print("[media] pubmed/europepmc ...")
        try:
            research["pubmed"] = search_pubmed()
            print(f"  {len(research['pubmed'])} papers")
        except Exception as exc:  # noqa: BLE001
            research["pubmed_error"] = str(exc)
            print(f"  ERROR: {exc}")
            print("  hint: agent should WebFetch PubMed/Europe PMC and write research.json")

    (run_dir / "research.json").write_text(
        json.dumps(research, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    theme = write_brief(run_dir, research)

    checklist = (ROOT / "pipeline" / "publish" / "checklist.md").read_text(encoding="utf-8")
    (run_dir / "POST_ME.md").write_text(
        "\n".join(
            [
                f"# Постить сегодня ({args.date})",
                "",
                f"Тема: **{theme['theme']}**",
                "",
                "Черновики появятся здесь после агента `/media-daily`:",
                f"- `{run_dir.as_posix()}/draft-dzen.md`",
                f"- `{run_dir.as_posix()}/draft-vc.md`",
                f"- `{run_dir.as_posix()}/draft-site.md`",
                "",
                "Копии для удобства: `media/outbox/`",
                "",
                checklist,
            ]
        ),
        encoding="utf-8",
    )

    print(f"[media] theme: {theme['theme']}")
    print(f"[media] brief: {run_dir / 'brief.md'}")
    print("[media] next: /media-daily in Cursor (or write drafts into runs/)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
