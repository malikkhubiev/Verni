# Верни себе себя

Индивидуальная 7-дневная программа. Сайт и продажи на **reg.ru (PHP + MySQL)** — без VPS.

| | |
|--|--|
| Сайт | https://malik-khubiev.ru/ |
| Запись на встречу | https://malik-khubiev.ru/vstrecha.html |
| Админка | https://malik-khubiev.ru/leads.php |
| Цена программы | **65 000 ₽** (в `config.php` → `product.price_rubles` и в HTML) |
| Вход | бесплатная предварительная встреча (~60 мин, Яндекс Телемост) |

Состояние на **2026-12-05**.

---

## Репозитории

Корень этого проекта и папка `site/` — **два разных git-репозитория**.

| Репо | Remote | Что внутри |
|------|--------|------------|
| Корень (`Verni`) | `github.com/malikkhubiev/Verni` | README, `course/`, `docs/`, кастдев |
| [`site/`](site/) (`life_energy`) | `github.com/malikkhubiev/life_energy` | лендинг, PHP API, админка, деплой на reg.ru |

Деплой на хостинг идёт из репозитория **`site/`** (push в `main` → GitHub Action FTP). Корневой репо на reg.ru не выкладывается.

---

## Что в проекте

| Часть | Где | Зачем |
|-------|-----|--------|
| Лендинг + PHP | [`site/`](site/) на reg.ru | Заявки, ЮKassa, Метрика, админка, SEO/AI |
| Материалы курса | [`course/`](course/) | Тексты дней 1–7, Политбюро, локальный ридер |
| Документы | [`docs/`](docs/), [`Custdev.md`](Custdev.md) | ЮKassa/договор, реклама, сценарий кастдева |
| Заметки | [`task.txt`](task.txt), [`Профессионализм.txt`](Профессионализм.txt) | Черновики задач / принципы |

Старый FastAPI/VPS/`backend/` удалён. Telegram-бот в воронке продаж **не используется** (форма на сайте).

---

## Продукт и воронка

```
Директ / органика / рекомендации
  → лендинг / (скроллы секций, доп. страницы)
  → /vstrecha.html — заявка (имя, email, телефон)
  → success.html «скоро свяжемся»
  → админка /leads.php
  → сохранить ссылку Телемоста → провести встречу
  → 💎 сгенерировать ссылку ЮKassa → 📋 скопировать → отправить клиентке
  → оплата на стороне ЮKassa
  → webhook → статус paid + offline-цель booked_meeting в Метрику
```

- Дубликаты **email** или **телефона** новую заявку не создают (клиентке всё равно показывается успех).
- Доступ к программе после оплаты согласуется **вручную** (автовыдачи канала в этом репо нет).

---

## Админка

Общий пароль — [`site/config.php`](site/config.php) → `admin_password`. Сессия одна на три раздела.

| URL | Раздел |
|-----|--------|
| `/leads.php` | Заявки |
| `/sales.php` | Продажи и деньги |
| `/traffic.php` | Трафик и воронка |

Общие действия в шапке: **Скачать CSV** (календарь «с / по»), **Очистить БД**, выход.

### Заявки (`/leads.php`)

По каждой заявке:

| Кнопка | Действие |
|--------|----------|
| поле Телемост + ✅ | сохранить / изменить ссылку `telemost.yandex.ru` |
| 🚀 | открыть сохранённый Телемост |
| 💎 | создать платёжную ссылку ЮKassa |
| 📋 | скопировать ссылку (если уже есть и не canceled) |
| 💵 | оплачено (`payments.status = succeeded`) |
| 🤍 | вручную отправить offline `booked_meeting` в Метрику |
| комментарий + ✅ | почему не идём дальше |
| ❌ | удалить заявку |

### Продажи (`/sales.php`)

Выручка, эквайринг (`amount − income_amount`), чеки (~1%, СБП 1,5%), прибыль; счётчики заявок/оплат; список платежей и флаг `metrika_sent`.

### Трафик (`/traffic.php`)

Уникальные визиты (cookie + localStorage `vs_vid`):

1. **Внимание:** зашли / >10 сек / >60 сек (`vs_dwell_sec` суммируется по страницам)
2. **Скроллы и воронка:** советы → узнавание → приглашение → встреча → этапы → формат → запись → клик по форме
3. **Доп. страницы:** программа / кому / FAQ / оферта / политика ПДн / согласие

**CSV** — выгрузка визитов с dwell, скроллами, hit-флагами и привязкой к заявке (для разбора «кто платит»).

**Очистить БД** — модалка, подтверждение словом `ОЧИСТИТЬ` (таблицы `leads`, `payments`, `visitors`).

---

## Оплата (ЮKassa)

1. В заявках 💎 → API ЮKassa → `confirmation_url`
2. Ссылку отправляешь клиентке (публичная `/oplata.php?t=…` — legacy/token-flow, основной сценарий — ссылка из админки)
3. HTTP-уведомления ЮKassa:  
   `https://malik-khubiev.ru/api/yookassa_webhook.php`  
   события: `payment.succeeded`, `payment.canceled`, `payment.waiting_for_capture`
4. После оплаты: [`site/pay_success.php`](site/pay_success.php)

Секреты магазина — в `config.php` (`yookassa.shop_id`, `yookassa.secret_key`). Чек 54-ФЗ: `vat_code`, `tax_system_code`, `payment_subject`, ставки чеков.

Тестовая карта ЮKassa: `5555 5555 5555 4444`.

Договор / ставки эквайринга — в [`docs/money/`](docs/money/).

---

## Метрика и Директ

| | |
|--|--|
| Счётчик | `114593555` |
| Цель оплаты | `booked_meeting` (offline из webhook/админки, **не** `reachGoal` из браузера админки) |
| На сайте | скролл-цели / `view_vstrecha`; **ценность оплаты** — только после 🤍 или успешного платежа |

OAuth-токен (`metrika.oauth_token`) — в `config.php`. Права приложения: `metrika:read`, `metrika:write`, `metrika:offline_data`.

В Директе оптимизация на `booked_meeting`. UTM на объявлениях + автопометка `yclid`.

---

## База (MySQL на reg.ru)

Таблицы создаются/дополняются при первом обращении к PHP.

| Таблица | Содержимое |
|--------|------------|
| `leads` | Заявки, UTM, yclid, ClientID, `visitor_key`, `pay_token`, `telemost_url`, `admin_comment`, статус `new`/`converted` |
| `payments` | Платежи ЮKassa, `confirmation_url`, суммы/комиссии, `metrika_sent` |
| `visitors` | Уникальные визиты, dwell, hit-страницы, метки скроллов, `touched_form` |

Параметры — `config.php` → `db.*` (шаблон: [`site/config.example.php`](site/config.example.php)).

`config.php` в git **не коммитится** ([`site/.gitignore`](site/.gitignore)). На хостинг заливается отдельно по FTP.

---

## Структура `site/`

Публичные URL (`/vstrecha.html`, `/offer.html`, `/leads.php` …) **не менялись**: файлы лежат в папках, `.htaccess` отдаёт их по старым адресам.

```
site/
  index.html                 # главная (в корне)
  pages/                     # клиентские страницы
    vstrecha.html, programma.html, komu.html, faq.html, success.html
  legal/                     # юридические документы
    offer.html, privacy.html, consent.html
  admin/                     # заявки / продажи / трафик
    leads.php, sales.php, traffic.php
  oplata.php, pay_success.php
  css/site.css
  js/site.js                 # форма, трекинг vs_vid/dwell/scroll, UI админки
  img/
  api/
    submit.php, track.php, admin_pay_link.php
    yookassa_webhook.php, pay_create.php
  lib/
    db.php, storage.php, payments.php, visitors.php
    yookassa.php, metrika.php, admin.php
  config.php                 # секреты (не в git)
  config.example.php
  .htaccess                  # www→apex + rewrite pages/legal/admin
  .github/workflows/deploy.yml
  robots.txt, sitemap.xml, site.webmanifest, humans.txt
  llms.txt, ai.txt, openapi.yaml
  ai/program.json, pricing.json, contact.json
  .well-known/ai-plugin.json
  certs/
```

Слой для AI/поисковиков: `llms.txt`, `ai.txt`, OpenAPI, JSON в `/ai/`.

---

## Деплой на reg.ru

Репозиторий для деплоя — **`site/`** (`life_energy`), не корень `Verni`.

1. БД MySQL создана в панели reg.ru; пользователь с доступом (пример имени БД в `config.example.php`: `u3688846_course_db`).
2. Один раз залить `config.php` по FTP (Actions его не выкладывает).
3. Код: push в `main` репо `site/` → workflow [`site/.github/workflows/deploy.yml`](site/.github/workflows/deploy.yml) → FTP в `/www/malik-khubiev.ru/`, либо ручной FTP.
4. В ЮKassa указать URL webhook (см. выше).
5. В Метрике цель `booked_meeting` (JS-событие, условие «совпадает»).

Секреты GitHub Actions: `FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD`.

**Важно:** в `.htaccess` не форсировать HTTPS через `%{HTTPS}` за nginx — будет цикл редиректов. HTTPS включает панель/nginx. Правило www→apex уже есть.

### Защита (приложение + край)

В коде `site/`: rate limit по IP на логин админки, `submit` / `track` / `pay_create` / webhook; CSRF и ужесточённая cookie-сессия админки; PDO prepared statements.

Это **не** заменяет защиту от объёмного DDoS. На shared reg.ru при флуде соединений PHP уже поздно. Рекомендуется внешний слой:

1. **Cloudflare Free** (DNS proxied / «оранжевое облако») на `malik-khubiev.ru`, или анти-DDoS/WAF в панели reg.ru.
2. App rate limit — второй слой (брутфорс логина, спам форм).

---

## Курс (`course/`)

На reg.ru и в продающую воронку **не деплоится**.

| Путь | Назначение |
|------|------------|
| `День 1.md` … `День 7.md` | Материалы программы |
| `Политбюро/` | Содержание, цели дней, философия, оформление |
| `source/` | Черновики / исходники тем |
| `reader/` | Локальный редактор-превью (FastAPI) |
| `together.py`, `index.html` | Вспомогательные скрипты/сборка |

Локальный ридер:

```bash
cd course/reader
pip install -r requirements.txt
python start.py
# http://127.0.0.1:8765
```

---

## Документы (`docs/`, корень)

| Путь | Что |
|------|-----|
| [`docs/money/`](docs/money/) | Договор ЮKassa, письма, выгрузки |
| [`docs/рекламная компания.txt`](docs/рекламная%20компания.txt) | Заметки по Директу |
| [`Custdev.md`](Custdev.md) | Скрипт кастдев-встречи |
| [`Профессионализм.txt`](Профессионализм.txt) | Принципы работы |

---

## Чеклист оператора

1. Смотреть заявки в `/leads.php`
2. Сохранить ссылку Телемоста → провести встречу (кастдев — [`Custdev.md`](Custdev.md))
3. Если идём дальше: 💎 → 📋 → отправить ссылку на оплату
4. Дождаться `succeeded` (или 🤍 в Метрику вручную)
5. Трафик и деньги — `/traffic.php` и `/sales.php`; при необходимости CSV

---

## Ограничения

- Нет Telegram-бота и автовыдачи доступа из этого репо — после оплаты всё вручную.
- Offline-конверсии в отчётах Метрики могут доезжать до ~3 часов.
- Цена на лендинге сейчас статична в HTML; источник для платежей — `product.price_rubles` в `config.php`.
