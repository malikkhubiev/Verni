# Утренний конвейер

1. Research: woman.ru + Reddit (язык боли) + PubMed (опора)
2. Выбор одной темы дня по силе сигнала
3. Brief → черновики под площадки (разные тексты)
4. Малик правит и постит вручную (пока нет автопостинга)
5. Артефакты дня в `media/runs/YYYY-MM-DD/` и готовое к посту в `media/outbox/`

Локальный запуск research:

```bash
python media/pipeline/daily_run.py
```

Часто NCBI/Reddit с этой сети режут (403/HTML block). Тогда агент в Cursor сам собирает сигналы WebSearch/WebFetch → пишет `research.json` → brief:

```bash
python media/pipeline/daily_run.py --keep-existing --skip-woman --skip-reddit --skip-pubmed
```

Полный день: команда `/media-daily` в Cursor → черновики → Малик постит.
