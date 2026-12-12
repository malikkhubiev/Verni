# Media

Женская медиасеть Малика Хубиева: узнавание людьми, поисковиками и нейросетями.
Рекламой пока не зарабатываем. Telegram нет.

## Структура

```
media/
  knowledge/     # база знаний (миссия, голос, каналы, запреты)
  pipeline/      # код research + publish
  runs/YYYY-MM-DD/  # артефакты дня
  outbox/        # готовые черновики «постить»
  .env           # секреты (не в git)
```

## Утро

В Cursor: `/media-daily` (агент research + черновики).

Или только код:

```bash
python media/pipeline/daily_run.py
```

Ты правишь `media/outbox/*` и постишь вручную.

## Pinterest

Ключи: `media/.env` (см. `.env.example`).

1. В Pinterest Developers → Redirect URI: `http://localhost:8765/callback`
2. Из папки `media/`:

```bash
python -m pipeline.publish.pinterest auth
python -m pipeline.publish.pinterest boards
# PINTEREST_BOARD_ID=... в .env
python -m pipeline.publish.pinterest pin --title "..." --description "..." --link "https://malik-khubiev.ru/" --image-url "https://..."
```

Trial: пины через API видны только владельцу, пока нет Standard.
