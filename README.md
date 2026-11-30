Локально: `python run_local.py`. VPS: `deploy/setup_vps.sh` / `deploy/push_to_vps.ps1`.



# Верни себе себя



14-дневная программа: вернуть яркость жизни и взрослую волю через работу с состоянием, телом, вниманием и средой.



Это **единственный Markdown-файл** репозитория. Вся операционная и техническая документация — здесь. Полное исходное ТЗ — в [`task.txt`](task.txt).



Состояние кода зафиксировано на **2026-11-23**.



## 5 главных вещей



1. **Продукт** — 14-дневная программа «Верни себе себя» (состояние, тело, внимание, среда). Продажа через `@teacher_life_bot`; уроки и материалы — в **закрытом Telegram-канале**, не в отдельном приложении.

2. **Один сервис** — FastAPI в `backend/` на **своём VPS** (Postgres, ЮKassa, вебхуки, админка). Лендинг — статика `site/` на **reg.ru** (https://malik-khubiev.ru/).

3. **Путь** — форма на сайте (имя, почта, телефон) → deep-link в бота → приветствие + кнопка оплаты → созвон Телемост вручную → оплата, когда готова. В канал не кидаем; контакт в боте не просим.

4. **Документация здесь** — этот файл единственный Markdown в репозитории; исходное ТЗ — [`task.txt`](task.txt). Mini App, CMS программы, diagnosis-бот и AI-черновики **удалены** из кода.

5. **Оператор** — единая админка `/admin` (участницы, платежи, даты набора, тексты ботов, поведение лендинга, бэкап). Аудио и посты по дням автор выкладывает **вручную в канале**.



---



## Оглавление



1. [Стек и роли сервисов](#стек-и-роли-сервисов)

2. [Архитектура](#архитектура)

3. [Что удалено / вырезано](#что-удалено--вырезано)

4. [Модули (feature flags)](#модули-feature-flags)

5. [User flow](#user-flow)

6. [Что видит и делает участница](#что-видит-и-делает-участница)

7. [Что видит и делает админ](#что-видит-и-делает-админ)

8. [Инвентарь возможностей](#инвентарь-возможностей)

9. [База данных](#база-данных)

10. [API (карта маршрутов)](#api-карта-маршрутов)

11. [Структура репозитория](#структура-репозитория)

12. [Переменные окружения](#переменные-окружения)

13. [Локальный запуск](#локальный-запуск)

14. [Деплой (VPS + reg.ru)](#деплой-vps--regru)

15. [Чеклист автора / оператора](#чеклист-автора--оператора)

16. [Яндекс.Метрика и Директ](#яндексметрика-и-директ)

17. [Ограничения](#ограничения)

18. [Тесты](#тесты)



---



## Стек и роли сервисов



| Часть | Где | URL / назначение |

| --- | --- | --- |

| Лендинг | `site/` на reg.ru | https://malik-khubiev.ru/ |

| Backend (всё остальное) | `backend/` на VPS | `APP_BASE_URL` (например `https://api.example.com`) |

| Бот продаж / курса | тот же backend | `@teacher_life_bot` |

| Закрытый канал | Telegram | invite после оплаты; материалы курса публикуются **в канале** |

| Единая админка | `/admin` (+ разделы) | пароль при первом входе (хеш в БД) + сессия |

| Опционально: английский | тот же backend | `FEATURE_ENGLISH=true` + второй токен/канал |

| Оплаты | ЮKassa | webhook + синхронизация pending |

| Аналитика рекламы | Метрика `114593555` + `/admin/behavior` | цели + UTM / yclid |

| БД | PostgreSQL на проде, SQLite локально | одна схема на всё |

| Redis | нет | уведомления через таблицу `notification_jobs` |



**Root Directory** на VPS: `backend`.



---



## Архитектура



```

Яндекс.Директ

     ↓

malik-khubiev.ru (reg.ru, статика site/)

     ↓  клик в Telegram + трекинг /api/intent, /api/behavior

@teacher_life_bot + ЮKassa (VPS FastAPI)

     ↓  успешная оплата → одноразовая invite

Закрытый канал (аудиоуроки live + тексты/объявления)

     ↓

Единая админка /admin (+ behavior / payments / dates / texts)

     Уведомления TG (очередь в БД)

     Материалы курса — в закрытом канале (content/ на диске как исходники автора)



Параллельно (опционально):

  english-бот → тот же sales-flow, другой продукт/канал (без grant «основного» курса)

```



Принципы:



- Один сервис FastAPI, одна БД, один деплой.

- Доступ к курсу: оплата / ручной grant → invite в закрытый канал. Материалы и голосовые — **в канале**, не в отдельном Mini App / CMS.

- Логи: stdout → VPS. Таблица `system_logs` **удалена**; аудит админов (`admin_audit`) остаётся.

- Схема БД: локально SQLite при старте всегда drop+create; на VPS один раз `RESET_DATABASE=true`, потом выключить.

- Уведомления: дедуп по уникальному ключу + атомарный claim; глобальный стоп-кран; устойчивость к рестартам VPS через БД-очередь (без Redis/Celery).



---



## Что удалено / вырезано



| Было | Стало |

| --- | --- |

| Telegram Mini App `/app/` | Удалён. Курс живёт в закрытом канале |

| Аудиоплеер / `/api/course/media` / admin audio upload | Аудиоуроки автор выкладывает в канал |

| Бот диагностики `@analysis_life_bot` + STT (Google/ffmpeg) | Удалён. Ответы/шкалы не через голос-бот |

| OpenAI + AI-черновики CMS (`/api/admin/ai/*`) | Удалены |

| CMS программы (сид, CRUD дней/шагов, publish-scope, clone) | Удалены |

| Роли админов (`AdminUser`, owner/admin/editor/analyst) | Пароль при первом входе (scrypt в БД) |

| `system_logs` в Postgres | Только stdout / VPS |

| `archive/diagnosis-bot-legacy/` | Удалён из репозитория |

| Отдельные md-инструкции (`func.md`, `FEATURES.md`, аудиты `content/course/00_*.md`) | Всё сведено в этот README |



`content/course/*.txt` остаются на диске как материалы автора; в БД не сидятся.



---



## Модули (feature flags)



Живые опциональные модули в `backend/app/features/`:



| Env | Папка | Дефолт | Смысл |

| --- | --- | --- | --- |

| `FEATURE_ENGLISH` | `english/` | `false` | Второй бот/продукт english (нужны ещё `ENGLISH_TELEGRAM_*`) |

| `FEATURE_NOTIFICATIONS` | `notifications/` | `true` | Фоновые TG-напоминания (+ `NOTIFICATIONS_ENABLED`) |



Выкл → `false` в env. Удалить модуль навсегда → снести папку + строку в `registry.MODULE_PATHS`.



Ядро вне features: сайт-API, life-бот, ЮKassa, канал, админка, Метрика/behavior, уведомления.



English фактически включается только если `FEATURE_ENGLISH=true` **и** заданы токен + channel id (`is_english_telegram_configured`).



---



## User flow



### Основной путь (продажа → курс)



```

Директ → site (malik-khubiev.ru)

  → скролл / клик «в Telegram» (behavior + Метрика)

  → /start в @teacher_life_bot (UTM/yclid через tracking token)

  → «Показать номер» → оплата ЮKassa

  → webhook / синк → invite в закрытый канал

  → вступление → закреп канала

  → материалы и аудиоуроки в канале (14 дней)

  → напоминания из бота (если notifications вкл.)

```



### Оператор



```

/admin + Метрика

  → смотрит воронку, поведение, платежи

  → правит даты / тексты ботов / участниц / уведомления

  → выдаёт или отзывает доступ

  → закреп канала, уведомления, бэкап JSON

```



---



## Что видит и делает участница



### На сайте



- Лендинг программы, оффер, success после оплаты (редирект ЮKassa).

- Кнопка в Telegram; UTM и yclid уходят в API и в бота.

- Счётчик Метрики; цели доскролла и `view_offer` / `tg_click`.

- Динамика цены / мест / дат набора с `GET /api/dates`.



### В боте `@teacher_life_bot`



- Старт с привязкой к визиту (Метрика ClientID, UTM).

- Показ цены / «Показать номер» / ссылка на оплату ЮKassa.

- После оплаты — одноразовая invite-ссылка в канал.

- Тексты кнопок и сообщений правятся в `/admin/texts` (не в env).



### В канале



- Закреп с предупреждением не выходить.

- Аудиоуроки и материалы публикуются автором **в реальном времени**.

- Без членства в канале доступа к контенту курса нет.



### English (если включён)



- Отдельный бот / цена / канал; тот же checkout-flow.

- Invite в english-канал; **без** grant основного продукта `program`.



---



## Что видит и делает админ



Вход: пароль задаёте при первом открытии `/admin` (хеш scrypt в `app_settings`); далее сессия 7 дней (`admin_token` / `X-Admin-Token`). ПДн клиенток (имя, телефон, email, username) хранятся зашифрованными (Fernet, ключ `PII_ENCRYPTION_KEY`).



Единая навигация (`admin_nav.js`): Обзор → Участницы → Аналитика → Поведение → Платежи → Даты → Тексты → Журнал.



### `/admin` — обзор платформы (`platform.html`)



| Блок | Что видно / чем управляем |

| --- | --- |

| Вход | Сохранение токена; сводка: число участниц, с доступом, в канале, статус БД |

| Участницы | Поиск; таблица; **Выдать / Отозвать** доступ; закреп канала |

| Аналитика | Воронка (по доступу / каналу / `current_day`); когорты; CSV |

| Уведомления | Поставить дневные; отправить due; стоп-кран / снять |

| Журнал / аудит / бэкап | Логи — stdout / VPS; аудит действий; JSON-бэкап участников/когорт/settings |



### `/admin/behavior` — поведение на лендинге



- Визиты: UTM, yclid, доскроллы секций, dwell / time_to (avg, median, min, max).

- Флаги воронки: bot_started, show_phone, payment_*, клик в Telegram.

- Фильтры, группировки, сравнение «хороших/плохих», выгрузка `.txt` и JSON.



### `/admin/payments`



- Клиенты и платежи ЮKassa.

- Синхронизация pending; повторная отправка invite.

- Статусы: pending / succeeded / canceled / fulfilled.



### `/admin/dates`



- Даты набора / старта курса, цена, места в `app_settings`.



### `/admin/texts`



- Тексты ботов продаж (life / english): правки в БД, сброс к дефолтам.



### Чего нет в UI



- CMS программы / редактор дней и шагов — удалены.

- Синтез аудио — нет; голосовые только руками в канале.

- AI-черновики / диагностика — удалены.

- Красивый PDF — нет; есть JSON snapshot / CSV.

- Полный `pg_dump` — логический JSON-бэкап с checksum, не замена бэкапа Postgres на VPS.



---



## Инвентарь возможностей



Метки: **core** | **optional** | **cut**.



### Сайт



| Возможность | Статус |

| --- | --- |

| Лендинг, оферта, success | **core** |

| Intent → `t.me?start=` + behavior-трекинг | **core** |

| Метрика JS + headline scroll goals | **core** |

| SEO robots/sitemap/webmanifest | **core** |

| AI discovery (`ai.txt`, `llms.txt`, plugin) | **optional** |

| `vercel.json` | **legacy** (хостинг сейчас reg.ru) |



### Оплаты



| Возможность | Статус |

| --- | --- |

| Checkout ЮKassa, webhook, sync pending (~8 с) | **core** |

| Fulfill + одноразовая invite | **core** |

| Resend invite, статусы заказа | **core** |

| Чек 54-ФЗ (РИД) | **core** |

| Продукт `program` | **core** |

| Продукт `english` | **optional** (`FEATURE_ENGLISH`) |

| Идемпотентность `webhook_events` | **core** |



### Боты



| Возможность | Статус |

| --- | --- |

| Life: `/start`, contact → checkout, invite | **core** |

| Deep-link tracking / Metrika CID | **core** |

| Тексты из БД (`/admin/texts`) | **core** |

| Webhook на проде / polling локально | **core** / local |

| English webhook | **optional** |

| Diagnosis / STT / голос | **cut** |



### Контент курса



| Возможность | Статус |

| --- | --- |

| Материалы в закрытом Telegram-канале | **core** |

| Исходники `content/course/*.txt` на диске | **author materials** (не сидятся в БД) |

| CMS / сид / CRUD / publish-scope | **cut** |

| AI drafts / OpenAI | **cut** |



### Уведомления



| Возможность | Статус |

| --- | --- |

| Очередь `notification_jobs`, claim, halt/resume | **core** (флаг) |

| Runner каждые 60 с | **core** при `FEATURE_NOTIFICATIONS` |



### Аналитика



| Возможность | Статус |

| --- | --- |

| Behavior dashboard + export | **core** |

| Funnel / cohorts / CSV (без days/materials CMS) | **core** |

| Метрика Measurement Protocol из бота | **core** (нужен MP token) |

| `admin_audit` | **core** |

| Report snapshots | **optional** |



---



## База данных



Прод: `DATABASE_URL=postgresql+asyncpg://…`. Локально: SQLite `backend/data/app.db`.



Миграции Alembic (`001_platform_mvp`, `002_full_platform`) есть в репозитории; при старте также `init_db` (на SQLite — всегда чистая схема; на Postgres — wipe только при `RESET_DATABASE=true`).



| Таблица | Смысл |

| --- | --- |

| `clients` | Покупательницы: TG, UTM, Метрика |

| `payments` | Заказы ЮKassa, продукт (`program` / `english`), статусы, fulfill |

| `invite_links` | Одноразовые ссылки в канал |

| `tracking_sessions` | Короткий `start=` токен → ClientID / UTM |

| `behavior_visits` / `behavior_sections` | Поведение на сайте |

| `webhook_events` | Идемпотентность вебхуков |

| `participants` | Участницы (`product_code`), доступ, канал, день, когорта |

| `behavior_events` | События поведения / воронки курса |

| `notification_jobs` | Очередь напоминаний с дедупом |

| `admin_audit` | Аудит действий админов |

| `cohorts` / `report_snapshots` | Когорты, снимки отчётов |

| `app_settings` | Даты набора, halt notify, тексты и прочие ключ–значение |



Удалены из актуальной схемы: CMS (`program_versions`, `course_*`, `step_*`, `day_progress`), `admin_users`, `system_logs`, `assessments` / `daily_reports` / `weekly_reviews`, `audio_sessions`, `content_drafts` (AI).



---



## API (карта маршрутов)



Авторизация админки: `POST /api/admin/setup` (первый раз) или `/api/admin/login` → токен сессии в `X-Admin-Token` / cookie.



### Публичные / сайт / оплаты / боты



| Метод | Путь | Назначение |

| --- | --- | --- |

| GET | `/api/health` | Живость, флаги ЮKassa/Telegram/БД/features |

| GET | `/`, `/api` | Хаб / карта ссылок |

| GET | `/success.html`, `/offer.html` | Зеркала страниц |

| POST | `/api/intent` | Токен для `t.me?start=` (Метрика + UTM) |

| POST | `/api/behavior` | Апсерт визита лендинга |

| GET | `/api/behavior/stats` | Дашборд поведения (JSON) |

| GET | `/api/behavior/export.txt` | Выгрузка поведения |

| POST | `/api/yookassa/webhook` | Уведомления оплаты |

| POST | `/api/telegram/webhook` | Бот курса |

| POST | `/api/telegram/english/webhook` | Бот english (если фича вкл.) |

| GET | `/api/pay/{order_id}`, `/api/orders/{order_id}` | Редирект/статус заказа |

| GET/PUT | `/api/bot-texts…`, `/api/dates`, `/api/clients`, `/api/payments…` | Админские API продаж |



### Админка (участницы / канал / notify)



| Метод | Путь |

| --- | --- |

| GET | `/api/admin/dashboard`, `/participants`, `/notifications`, `/logs`, `/audit` |

| POST | `/api/admin/participants/grant`, `/revoke` |

| POST | `/api/admin/channel/pin` |

| POST | `/api/admin/notifications/halt`, `/resume`, `/process`, `/enqueue-all`, `/test` |



### Админка аналитика / backup (`platform_full.py`)



| Область | Пути |

| --- | --- |

| Аналитика | `analytics/funnel\|cohorts\|participant\|export.csv`, `reports/snapshot` |

| Когорты | `/api/admin/cohorts` |

| Бэкап | `backup/export`, `verify`, `restore` |



Статика: `/admin`, `/admin/behavior|payments|dates|texts`, `/static/`, опционально `/img`.



**Нет:** `/app/`, `/api/course/*`, `/api/admin/ai/*`, `/api/admin/diagnosis*`, `/api/telegram/diagnosis/webhook`.



---



## Структура репозитория

**Важно:** `course/reader` — локальный редактор материалов курса. На VPS и на хостинг сайта (reg.ru) не выкладывается.




```

.

├── README.md                 ← вы здесь (вся документация)

├── task.txt                  ← полное ТЗ

├── backend/                  ← единственный деплой API/ботов/админки

├── site/                     ← лендинг на reg.ru

├── content/                  ← исходники текстов курса

├── docs/                     ← не код: реклама, договоры/письма (money/)

└── backups/                  ← локальные снимки SQLite (не источник правды для прода)

```



### Корень



| Путь | За что отвечает |

| --- | --- |

| `README.md` | Единая документация проекта |

| `task.txt` | Исходное ТЗ и критерии готовности |



### `backend/` — приложение



| Путь | За что отвечает |

| --- | --- |

| `Dockerfile` / `Procfile` / `deploy/` | Сборка и запуск на VPS |

| `requirements.txt` | Python-зависимости |

| `alembic.ini` + `alembic/` | Миграции схемы БД |

| `pytest.ini` + `tests/` | Контрактные и платформенные тесты |

| `data/` | Локальная SQLite и медиа (`data/media`) |

| `.env` | Секреты **только локально**, не в git |

| `static/` | HTML единой админки |



#### `backend/app/`



| Файл / папка | Роль |

| --- | --- |

| `main.py` | FastAPI: lifespan (webhooks, polling, sync ЮKassa, features), CORS, health, intent/behavior, платежи, страницы админки |

| `config.py` | Все настройки из env; спеки ботов life/english; продукты |

| `db.py` | Async SQLAlchemy; `init_db` (wipe SQLite / `RESET_DATABASE`) |

| `models.py` | ORM-модели |

| `logging_utils.py` | Редакция секретов в логах |

| `features/` | Опциональные модули `english`, `notifications` + `registry.py` |

| `routers/course_api.py` | Admin: участницы, канал, уведомления, логи/аудит |

| `routers/platform_full.py` | Аналитика, когорты, бэкап |

| `services/bot.py` | Логика бота продаж, polling, sync ЮKassa |

| `services/bot_copy.py` | Тексты ботов в БД |

| `services/telegram.py` | HTTP-клиент Telegram |

| `services/channel.py` | Invite, membership, закреп |

| `services/payments.py` | Создание/fulfill платежей, invite, списки |

| `services/yookassa.py` | API ЮKassa, сети webhook |

| `services/tracking.py` | Intent-токены для deep link |

| `services/behavior.py` | Визиты лендинга, stats, export |

| `services/metrika.py` | Measurement Protocol цели |

| `services/dates.py` | Даты набора / цена / места |

| `services/analytics.py` | Воронка с `formula`, когорты, CSV |

| `services/notifications.py` | Очередь, claim, стоп-кран |

| `services/admin_auth.py` | Пароль (scrypt) + HMAC-сессия |

| `services/pii.py` | Шифрование ПДн at rest (152-ФЗ) |

| `services/audit.py` | Запись `admin_audit` |

| `services/ru_log.py` | Русские логи → stdout |

| `services/backup.py` | JSON export / verify / restore |

| `services/activity_log.py` | Вспомогательное логирование воронки (stdout) |

| `scripts/` | migrate SQLite→PG, discover channel, local fulfill |



#### `backend/static/`



| Файл | Роль |

| --- | --- |

| `platform.html` | Главная единая админка `/admin` |

| `behavior.html` | Поведение лендинга |

| `payments.html` | Платежи и клиенты |

| `dates.html` | Даты набора |

| `texts.html` | Тексты ботов |

| `admin_nav.js` | Общая навигация всех разделов |

| `home.html` / `offer.html` | Вспомогательные страницы |



#### `backend/tests/`



| Файл | Роль |

| --- | --- |

| `test_platform_mvp.py` | Grant/revoke, init без CMS |

| `test_platform_full.py` | Funnel, когорты, backup |

| `test_architecture_rules.py` | Auth token-only, funnel, backup |

| `test_api_website.py` / `test_website_contract.py` | Контракт сайта ↔ API |

| `test_telegram_webhook.py` / `test_yookassa_webhooks.py` | Вебхуки |

| `test_db.py` | БД |

| `conftest.py` | Фикстуры |



### `site/` — лендинг



| Путь | Роль |

| --- | --- |

| `index.html` | Главный лендинг; `LIFE_API` → VPS; Метрика; behavior |

| `offer.html` / `success.html` | Оферта и страница после оплаты |

| `img/` | Герой, манифест, фото, favicon |

| `robots.txt` / `sitemap.xml` / `site.webmanifest` | SEO / PWA-мета |

| `ai.txt` / `llms.txt` / `humans.txt` / `.well-known/` | Машиночитаемые подсказки |

| `vercel.json` | Наследие headers (хостинг сейчас reg.ru) |

| `tests/test_static.py` | Проверки статики |



### `content/` — исходники курса



| Путь | Роль |

| --- | --- |

| `course/День_01_…День_14_….txt` | 14 дней программы (исходники автора, не сид в БД) |

| `course/доп_*.txt` | Доп. материалы (план 30 дней, созвоны, памятки…) |

| `course/index.html` / `struct.py` | Локальный просмотр / утилита структуры |

| `1. Ментальность/` … `3. Окружение/` | Тематические исходники до сборки в 14 дней |

| `Биография автора.txt`, `мысль.txt` | Материалы автора |

| `index.html` | Локальная витрина контента |



### `docs/`



| Путь | Роль |

| --- | --- |

| `money/` | Письма/договоры по оплатам (не код) |

| `рекламная компания.txt` | Черновики рекламы |



### `backups/`



Локальные копии SQLite перед переходом на Postgres. Не источник правды для прода.



---



## Переменные окружения



Секреты только в `backend/.env` (локально) или VPS Variables. **Не коммитить.**



### Обязательные (прод)



| Переменная | Назначение |

| --- | --- |

| `APP_BASE_URL` | Публичный URL VPS |

| `APP_ENV` | `production` на проде |

| `DATABASE_URL` | `postgresql+asyncpg://…` (если дали `postgres://` — заменить схему) |

| `SECRET_KEY` | Подпись сессий админки |

| `PII_ENCRYPTION_KEY` | Fernet-ключ для ПДн (обязателен на проде) |

| `SITE_URL` | `https://malik-khubiev.ru` |

| `CORS_ORIGINS` | `https://malik-khubiev.ru` (или `*` для отладки) |

| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHANNEL_ID` / `TELEGRAM_WEBHOOK_SECRET` | Бот курса + канал |

| `TELEGRAM_MODE` | На проде фактически всегда `webhook` |

| `YOOKASSA_SHOP_ID` / `YOOKASSA_SECRET_KEY` | Оплаты |

| `SECRET_KEY` | Секрет приложения |

| `METRIKA_COUNTER_ID` / `METRIKA_MP_TOKEN` | Цели из бота (MP) |



### Опциональные / флаги



| Переменная | Назначение |

| --- | --- |

| `FEATURE_ENGLISH` | Вкл. english-бот (`true` + токены) |

| `FEATURE_NOTIFICATIONS` / `NOTIFICATIONS_ENABLED` | Фоновые напоминания |

| `ENGLISH_TELEGRAM_*` | Второй продукт |

| `RESET_DATABASE` | `true` один раз — drop+create схемы на Postgres |

| `YOOKASSA_RECEIPT_DESCRIPTION` / `YOOKASSA_PAYMENT_SUBJECT` | Чек 54-ФЗ (РИД) |

| `PRODUCT_PRICE_KOPECKS`, `ENGLISH_PRODUCT_PRICE_KOPECKS` | Цены |

| `NOTIFY_MORNING_HOUR` / `NOTIFY_EVENING_HOUR` | Часы пушей |

| `ADMIN_TELEGRAM_IDS` | Доп. admin TG ids |



Локально без Postgres: дефолтный SQLite в `backend/data/app.db` (пересоздаётся при каждом старте).



---



## Локальный запуск



```bash

cd backend

python -m venv .venv

.venv\Scripts\activate

pip install -r requirements.txt

# секреты в backend/.env

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

```



- Админка: http://127.0.0.1:8000/admin  

- Health: http://127.0.0.1:8000/api/health  



При необходимости: `alembic upgrade head`, перенос `python -m app.scripts.migrate_sqlite_to_postgres`.



---



## Деплой (VPS + reg.ru)



### VPS



1. New Project → Deploy from GitHub; **Root Directory = `backend`**.

2. Добавить PostgreSQL; в сервис API: `DATABASE_URL=postgresql+asyncpg://…`.

3. Прописать все обязательные Variables (см. выше).

4. Домен: `vps domain` → подставить в `APP_BASE_URL`.

5. После деплоя: `GET /api/health` → `"database": true`.

6. ЮKassa → уведомления: `{APP_BASE_URL}/api/yookassa/webhook` (succeeded / canceled / waiting_for_capture).

7. После смены схемы один раз: `RESET_DATABASE=true` → деплой → вернуть `false`.



CLI (из `backend/`):



```bash

См. `deploy/setup_vps.sh` и `deploy/push_to_vps.ps1`.

### Telegram



1. Бот — админ канала: invite links, pin, просмотр участников.

2. В `/admin` → «Закреп канала».

3. English (если нужен): `FEATURE_ENGLISH=true` + webhook `{APP_BASE_URL}/api/telegram/english/webhook`.



### Сайт reg.ru



1. Залить содержимое `site/`.

2. В `index.html` `LIFE_API` = VPS URL.

3. SSL; в Директе ссылки на `https://malik-khubiev.ru/`.

4. CORS на API разрешает этот домен.



---



## Чеклист автора / оператора



1. Postgres на VPS + `DATABASE_URL` (+ при чистке схемы — одноразовый `RESET_DATABASE`).

2. Все секреты сменены с дефолтов.

3. Бот — админ канала; закреп из `/admin`.

4. `/admin` → загрузить/проверить программу → **опубликовать**.

5. Аудиоуроки — руками в канале по дням.

6. Сквозной тест: оплата или grant → канал → материалы → выход из канала отражается в `channel_status`.

7. Публикация `new_only` vs `all`.

8. Регулярный бэкап Postgres (+ опционально JSON из админки).

9. Метрика MP-токен и цели; UTM на объявлениях Директа.



---



## Яндекс.Метрика и Директ



Цели Метрики (идентификаторы, счётчик `114593555`):
- сайт: `view_vstrecha`, `meeting_lead` (главная на этапе встреч)
- бот/оплата (Measurement Protocol): `bot_started`, `payment_started`, `payment_success`, опционально `payment_canceled`

В проде на страницах сайта задайте `window.LIFE_API = "https://ваш-vps-домен"` до подключения `site/js/site.js`.
Заявки: `POST /api/leads`, список в `/admin/leads`.


Сайт: https://malik-khubiev.ru/  

Счётчик: `114593555`.  

Поведение с точными avg/median/min/max: **свой** `/admin/behavior`, не Метрика.  

Метрика/Директ — цели оптимизации рекламы, yclid, отчёты UTM.



### Цели воронки (JS-событие, идентификатор точно)



| ID | Смысл | Рекоменд. ценность |

| --- | --- | --- |

| `view_offer` | Доскролл до оплаты | 50 ₽ |

| `tg_click` | Клик в Telegram | 30 ₽ |

| `bot_started` | `/start` в боте | 150 ₽ |

| `show_phone` | «Показать номер» | 1 000 ₽ |

| `payment_started` | «Оплатить» | 15 000 ₽ |

| `payment_success` | Успешная оплата | 65 000 ₽ |



Оптимизация кампании в итоге на `payment_success`.



Доскроллы секций: `headline_*` / `section_*` (как на сайте в `data-headline`).



Measurement Protocol: Настройки счётчика → внизу «Безопасность…» → токен → `METRIKA_MP_TOKEN` в VPS. Без него цели из бота не доедут.



### Директ — UTM



- Ссылка объявления: только `https://malik-khubiev.ru/` (без UTM).

- Параметры URL — **у каждого объявления**, не у кампании/группы.

- Шаблон: `utm_source=yandex&utm_medium=cpc&utm_campaign=…&utm_content=…&utm_term={keyword}`



| Группа | `utm_campaign` | Примеры `utm_content` |

| --- | --- | --- |

| Проблемы | `problems` | `prob_life_no_joy`, `prob_energy_gone`, `prob_on_edge` |

| Решения | `solutions` | `sol_practices`, `sol_understand`, `sol_starts_state` |

| Премиум | `premium` | `prem_feel_life`, `prem_belongs_you`, `prem_inside` |



Включить автопометку `yclid`. Проверка: открыть сайт с тестовыми UTM → скролл → бот `/start` → строка в `/admin/behavior`.



---



## Ограничения



1. Postgres на VPS создаёте вы; без `DATABASE_URL` прод останется на SQLite (для облака нежелательно).

2. Без прав бота в канале не работают invite, membership и закреп.

3. Аудио не синтезируется и не хранится в Mini App — только ручная публикация в канале.

4. Нет Mini App / diagnosis / AI-черновиков / STT.

5. Нет drag-and-drop в UI; порядок через API/JSON.

6. Основной вход — пароль админки (setup при первом визите); личные ответы участниц — в карточке аналитики, не в CSV воронки.

7. JSON-бэкап — логический, не полный `pg_dump`.

8. Нет генерации красивого PDF; Excel — через CSV.

9. reg.ru / Директ / SSL — зона оператора.

10. Текст в `platform.html` может ещё упоминать «AI / диагностику» в подзаголовке — API этих разделов уже нет.



---



## Тесты



```bash

cd backend

pytest tests/test_platform_mvp.py -q

pytest tests/test_platform_full.py -q

pytest -q

```



Критерий готовности: рабочий пользовательский путь (сайт → бот → оплата → канал), единая админка, устойчивые уведомления и сквозные тесты. Наличие эндпоинта ≠ полная реализация функции.

