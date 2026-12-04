# Верни себе себя

Программа индивидуальной работы. Сайт и продажи живут на **reg.ru (PHP + MySQL)** — без VPS.

- Сайт: https://malik-khubiev.ru/
- Админка: https://malik-khubiev.ru/leads.php

Состояние на **2026-03-04**.

---

## Что это сейчас

| Часть | Где | Зачем |
|-------|-----|--------|
| Лендинг + PHP | [`site/`](site/) на reg.ru | Заявки, оплата ЮKassa, Метрика, админка |
| Материалы курса | [`course/`](course/) | Тексты дней, локальный ридер |
| Заметки по хостингу | [`деплой/`](деплой/) | FTP, reg.ru, секреты Actions |
| Документы | [`docs/`](docs/), [`Custdev.md`](Custdev.md) | Письма ЮKassa, кастдев |

Старый FastAPI/VPS/`backend/` удалён. Telegram-бот в воронке продаж не используется.

---

## Воронка

```
Директ / сайт
  → заявка на /vstrecha.html (имя, email, телефон)
  → «Скоро свяжемся и обсудим встречу» (без Telegram)
  → админка /leads.php
  → ⚡ сгенерировать ссылку ЮKassa → 📋 скопировать → отправить клиентке
  → оплата на стороне ЮKassa
  → webhook → статус paid + offline-цель booked_meeting в Метрику
```

Дубликаты **email** или **телефона** новую заявку не создают (клиентке всё равно показывается успех).

---

## Админка (`/leads.php`)

Пароль — в [`site/config.php`](site/config.php) (`admin_password`).

**Трафик (уникальные, cookie + localStorage `vs_vid`):**
- зашли на сайт
- были >10 сек и >60 сек (время суммируется по страницам в `vs_dwell_sec`)
- зашли на «личную встречу» (+ %)
- кликнули/тапнули форму (+ %)

**Продажи:** заявки, оплаты, выручка, отправки в Метрику.

**По заявке:**
- ⚡ — создать платёжную ссылку ЮKassa
- 📋 — скопировать её
- ✓ — вручную отправить offline `booked_meeting`
- ✗ — удалить заявку

**Очистить БД** — модалка, подтверждение словом `ОЧИСТИТЬ` (таблицы `leads`, `payments`, `visitors`).

---

## Оплата (ЮKassa)

1. В админке ⚡ → API ЮKassa → `confirmation_url`
2. Ссылку кидаешь клиентке (публичная `/oplata.php` без токена не нужна в основном сценарии)
3. HTTP-уведомления ЮKassa:  
   `https://malik-khubiev.ru/api/yookassa_webhook.php`  
   события: `payment.succeeded`, `payment.canceled`, `payment.waiting_for_capture`
4. После оплаты: [`pay_success.php`](site/pay_success.php)

Секреты магазина — в `config.php` (`yookassa.shop_id`, `yookassa.secret_key`). Чек 54-ФЗ: `vat_code`, `tax_system_code`, `payment_subject`.

Тестовая карта ЮKassa: `5555 5555 5555 4444`.

---

## Метрика и Директ

| | |
|--|--|
| Счётчик | `114593555` |
| Цель оплаты | `booked_meeting` (offline из админки/webhook, не `reachGoal` из браузера админки) |
| На сайте | скролл-цели / `view_vstrecha` по желанию; **ценность оплаты** — только после ✓ или успешного платежа |

OAuth-токен Метрики (`metrika.oauth_token`) — в `config.php`. Права приложения: `metrika:read`, `metrika:write`, `metrika:offline_data`.

В Директе оптимизация на цель `booked_meeting`. UTM на объявлениях + автопометка `yclid`.

---

## База (MySQL на reg.ru)

Создаётся/дополняется сама при первом обращении к PHP.

| Таблица | Содержимое |
|--------|------------|
| `leads` | Заявки, UTM, yclid, ClientID, `pay_token`, статус конверсии |
| `payments` | Платежи ЮKassa, `confirmation_url`, `metrika_sent` |
| `visitors` | Уникальные визиты, dwell, флаги vstrecha/form |

Параметры БД — `config.php` → `db.*` (пример: [`site/config.example.php`](site/config.example.php)).

`config.php` в git **не коммитится** (см. [`site/.gitignore`](site/.gitignore)). На хостинг заливается отдельно.

---

## Структура `site/`

```
site/
  index.html, vstrecha.html, programma.html, …   # лендинг
  js/site.js                                     # форма, трекинг, UI
  leads.php                                      # админка
  oplata.php, pay_success.php                    # оплата / возврат
  api/
    submit.php           # заявка с формы
    track.php            # визиты / dwell
    admin_pay_link.php   # ⚡ ссылка ЮKassa (только сессия админки)
    yookassa_webhook.php # уведомления оплаты
    pay_create.php       # создание платежа (legacy/token-flow)
  lib/
    db.php, storage.php, payments.php, visitors.php
    yookassa.php, metrika.php
  config.php             # секреты (не в git)
  config.example.php
  .htaccess              # www→apex; HTTPS делает nginx/панель (не форсить в htaccess)
  .github/workflows/deploy.yml   # FTP на reg.ru
```

---

## Деплой на reg.ru

1. БД `u3688846_course_db` (или своя) создана в панели; пользователь MySQL с доступом.
2. Один раз залить `config.php` по FTP (Actions его не выкладывает).
3. Код сайта — push в репозиторий `site/` → GitHub Action FTP, либо ручной FTP в `/www/malik-khubiev.ru/`.
4. В ЮKassa указать URL webhook (см. выше).
5. В Метрике цель `booked_meeting` (JS-событие, условие «совпадает»).

Секреты FTP для Actions: `FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD` (см. [`деплой/`](деплой/)).

**Важно:** в `.htaccess` не форсировать HTTPS через `%{HTTPS}` за nginx — будет цикл редиректов. HTTPS включает панель/nginx.

---

## Курс (`course/`)

Markdown-дни программы и локальный ридер (`course/reader/`) для правки/превью материалов. На reg.ru и в продающую воронку **не деплоится**.

---

## Чеклист оператора

1. Смотреть заявки в `/leads.php`
2. Позвонить / написать → договориться
3. ⚡ → 📋 → отправить ссылку на оплату
4. Дождаться `succeeded` (или ✓ в Метрику вручную, если нужно)
5. Трафик в шапке админки — без отдельного VPS

---

## Ограничения

- Нет Telegram-бота и автовыдачи канала из этого репо — доступ после оплаты согласуется вручную.
- Offline-конверсии в отчётах Метрики могут доезжать до ~3 часов.
- Цена на лендинге сейчас статична в HTML (динамический `/api/dates` с VPS убран).
