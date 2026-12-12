---
name: media-research
description: >-
  Researches women's pain language on woman.ru and Reddit and scientific
  anchors on PubMed for the media network. Use when gathering signals,
  choosing a content theme, or refreshing research.json.
---

# Media research

## Sources

| Source | Role | Publish? |
| --- | --- | --- |
| woman.ru | RU pain language | No |
| Reddit | EN/shared pain language | No |
| PubMed | Scientific anchor | Cite carefully |

## How

Prefer code:

```bash
python media/pipeline/daily_run.py
```

Modules: `media/pipeline/research/{woman_ru,reddit,pubmed}.py`.

If code fails, use WebSearch/WebFetch with the same intent and still write `research.json` into today's run folder.

## Output

- Raw: `media/runs/YYYY-MM-DD/research.json`
- Theme pick: `brief.md` + `theme.json`
- Science: PMID + title + year; no diagnosis claims
