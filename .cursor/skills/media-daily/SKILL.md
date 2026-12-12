---
name: media-daily
description: >-
  Runs the morning media pipeline for Malik Khubiev: research signals,
  pick one women's-pain theme, write Dzen/VC/site drafts for manual posting.
  Use when the user says media daily, /media-daily, утренний медиапрогон,
  or asks to prepare today's posts.
---

# Media daily

## Steps

1. Read `media/knowledge/*.md`.
2. Run `python media/pipeline/daily_run.py` from repo root.
3. Read today's `media/runs/YYYY-MM-DD/research.json` + `brief.md`.
4. Pick one theme from live signals (not a fixed 7-theme list).
5. Write three distinct drafts: `draft-dzen.md`, `draft-vc.md`, `draft-site.md`.
6. Mirror to `media/outbox/`; refresh `POST_ME.md`.
7. Tell Malik what to edit and post. Do not publish.

## Skills to load if needed

- `media-research` — deepen woman.ru / Reddit / PubMed
- `media-write` — voice, structure, AI Visibility

## Non-negotiables

See `media/knowledge/bans.md` and `channels.md`.
