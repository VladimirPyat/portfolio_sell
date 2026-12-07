# Архитектура

Краткое описание **реализованной** системы для людей. Проектный замысел агентов — в `agent_docs/plans/` (сюда не копируем).

## Назначение

Маркетинговый лендинг + чат-ассистент + оценщик ТЗ (S2a CLI). EU-бэкенд: процесс **chat** (`GET /health`, `POST /chat`) и отдельный процесс **mock estimate** (`POST /estimate`, `mode: mock`); публично — `api.agents-lab.ru` через Caddy (path split). Статический сайт с кейсами и **форма заявки** на RU-хостинге (письмо владельцу на Яндекс Почту). Чат не собирает контакты; после заявки EU-маркер `form_sent` не вызывается.

## Структура проекта

```
src/
  core/              # settings: режим APP_ENV + профиль config/app.yaml, YAML load, logging
  llm/               # порт ChatModel, конфиг задач, OpenAI-адаптер, фабрика, разбор JSON
    prompts/         # версионные промпты: chat + estimate_profile/blocks/items
  guard/             # редакция ПД, проверка размера, дневные лимиты по солёному хешу IP (в памяти)
  kb/                # база знаний: загрузка content/ (FAQ, возражения, кейсы, about/contacts), поиск по тегам/словам
  assistant/         # конвейер чата: классификация → ответ по KB → шаблоны; сессии в памяти; журнал промахов
  estimator/         # composer (types→units) + legacy blocks/items; profile; risks
  pricing/           # score_units (R1–R4) + legacy score; formatters
  proposal/          # KpDocument + plain-text render (HTML Jinja — S2b)
  analogs/           # lookup индекса аналогов (только агрегаты)
  api/               # FastAPI: GET /health, POST /chat; свой access-лог (без IP); /estimate здесь нет
config/
  app.yaml           # профили dev/prod: лимиты, chat, kb, ip, traces, estimate, log_level, site_origin, cors_origins
  llm/               # providers.yaml + task YAML (чат + estimate_*)
  estimator/         # profile, questions, blocks, stack_catalog
  pricing/           # catalog.yaml, rates.yaml
  analogs/           # analogs.yaml
content/
  cases/             # SSOT кейсов (order-scout, site-assistant)
  faq/               # FAQ по темам + objections/ (возражения, только для бота)
  site/              # контакты, виджет, форма заявки, policy/consent, assistant.md (шаблоны бота + карта сайта)
ai_landing/
  css/
    base.css         # токены / reset
    layout.css       # оболочка страницы
    components.css   # кнопки, карточки, виджет, форма заявки
    pages/           # home, case, faq, about, lead
  js/                # config + pd_redact + layout (общий header/footer) + widget + estimate + lead_form
  cases/             # HTML-витрина кейсов
  lead.html          # форма заявки; thanks.html — «Спасибо»
deploy/sweb/         # RU-хостинг (sweb): обработчик формы, только stdlib
  lead_handler/      # пакет: проверка, антиспам, лимит, SMTP, очередь, журнал, WSGI, CLI
  lead_config.json   # профили dev/prod обработчика (без секретов)
  .env.example       # шаблон env обработчика (сам .env — не в git)
  public_html/       # lead.cgi (вход CGI) + .htaccess
  probe/             # probe.cgi — разовая проба хостинга
  state/             # локальная очередь/счётчики/журнал (в gitignore, создаётся сам)
dev/
  site_check/        # проверка лендинга (секреты, CDN, форма, виджет /estimate, нет form_sent) + секреты deploy/sweb
  analogs_build/     # CSV → профили → data/analogs/index.jsonl (без текстовых полей)
  eval/              # CLI: estimate, sample, prelabel, review-*, run, report
tests/
  unit/ live/ fixtures/
scripts/
  dev/               # env, test, lint, typecheck, check, run
  estimator/         # estimate.sh; live_batch.sh (build-index / prelabel / eval-run)
  mock_estimate/     # stdlib HTTP: canned POST /estimate mode=mock (порт 8081)
  deploy/            # build_sweb_bundle.sh — архив для sweb (--api-base https://api.agents-lab.ru)
  maintenance/       # prune_traces.py — чистка журнала KB-промахов по сроку (по умолчанию сухой прогон)
Dockerfile           # образ chat (uvicorn --no-access-log, один worker)
compose.yaml         # chat :8080 + mock :8081 локально; на VPS ещё Caddy (profile vps)
Caddyfile            # общий вход VPS: api.agents-lab.ru path split + каталог на IP; лог без IP
data/                # индекс аналогов, eval, traces, tmp (часть в gitignore)
  analogs/           # index.jsonl + build_report.md (gitignore; без title/description/url)
  eval/work/estimator/   # profiles_all, sample, labels_* (gitignore; может содержать текст ТЗ)
  eval/results/estimator/ # прогоны калибровки + report (gitignore)
  traces/kb_miss/    # журнал KB-промахов YYYY-MM-DD.jsonl (в gitignore; редактированные вопросы, 30 дней)
docs/                # спеки; CSV аналогов — конфиденциально (не в git / не в промпты рантайма)
manuals/             # эта документация
agent_docs/          # планы и инструкции агентов
```

Конфиденциальность аналогов: свободный текст из CSV и evidence — только в игнорируемых `data/eval/work|results/estimator/`; индекс и отчёт сборки — агрегаты/счётчики без описаний проектов.


## Модули и границы

- **core** — секреты и режим (`APP_ENV`: `dev` / `prod`) из env; параметры режима (лимиты, уровень логов, `site_origin`, `estimate`) из `config/app.yaml`. В `prod` без `site_origin` бэкенд не стартует. Логи без тел сообщений пользователя.
- **llm** — application зависит от порта `ChatModel`; OpenAI SDK только в адаптере; конфиг задач/провайдеров — pydantic-схемы; в `prod` статический misconfig (YAML/промпт/ключ) валит старт; транзиентный транспорт → 503, отказ провайдера / невалидный JSON → 500 `internal`.
- **guard** — плейсхолдеры `[TYPE_REDACTED]` (PHONE, EMAIL, TELEGRAM, NUMERIC_ID); те же правила в `ai_landing/js/pd_redact.js`. Проверка размера сообщения. Дневные лимиты: ключ — SHA-256(соль дня ‖ IP), только в памяти; соль и счётчики меняются в полночь (`limits.day_timezone`).
- **kb** — при старте читает `content/` (FAQ, возражения, разделы кейсов, `about`/`contacts`), убирает `TODO(owner)` и комментарии, записи без ответа исключает, `#lead-form` превращает в `/lead.html`. Поиск без векторов: совпадение тегов, кейса, темы и ключевых слов (префиксы слов) + связанные возражения. Ошибка контента (дубль id, битый front matter) — бэкенд не стартует.
- **assistant** — два вызова LLM (классификатор и отвечающая модель, задачи `assistant_classify` / `assistant_answer`). Оффтоп, провокации и «свой проект» отвечаются шаблонами из `content/site/assistant.md` без второго вызова. Ответ проверяется кодом: только id из найденных записей, только ссылки из KB и карты сайта. Нет ответа в базе — шаблон + предложение отправить вопрос через форму заявки.
- **estimator** — офлайн-конвейер оценки ТЗ. **Default (S2a_v2 composer):** редакция ТЗ и ответов (`prepare_estimate_input`) → `estimate_profile` → правила профиля (gate / type / hard nodes / tier / kp_mode) → `composer` (types+tag rules → units) → research stub при необходимости → stack по unit keys → `score_units` (R1–R4) → вопросы (≤6) → fill `KpDocument` + plain-text render (без LLM на сборке). **Legacy** (`estimate.pipeline: legacy` / `--pipeline legacy`): blocks/items + `catalog.yaml`. Нормализация / code-added units — из `normalize_policy.yaml` (EST-002). Логи — только метаданные.
- **pricing** — `score_units` (часы юнитов × rate_class, reserve, calendar, `term_ru`/`price_ru`) и legacy `score` для blocks/items; чувствительность без I/O.
- **proposal** — схема `KpDocument`, fill из estimate, `render_kp_text` (stdlib). Judge KP — только eval (`dev.eval kp-judge`), не runtime сайта.
- **analogs** — lookup `data/analogs/index.jsonl` по категории / семейству / тегам; наружу только агрегаты (без id/текста). Нет файла → пустой индекс, `confidence=low`.
- **api (chat)** — `GET /health`, `POST /chat`. CORS: `dev` — открыт (без cookies), `prod` — allowlist `cors_origins` (www + apex). Методы GET/POST/OPTIONS. Access-лог uvicorn выключен, свой — только метод, шаблон маршрута, статус, длительность. Один процесс (сессии и лимиты в памяти). Маршрута `form_sent` нет. HTTP `/estimate` в этом процессе **нет**.
- **mock_estimate** (`scripts/mock_estimate/`) — отдельный stdlib-сервер на `:8081`: `POST /estimate` с `mode: "mock"` → canned JSON (сообщение + CTA на заявку). Можно остановить независимо от chat; публичный `/estimate` тогда может дать 502.
- **Caddy** — единственный публичный вход VPS на 80/443: `api.agents-lab.ru` (`/chat*`+`/health*` → chat, `/estimate*` → mock/КП) и `http://IP/` → демка каталога. TLS для API; access-лог без IP клиента. Подробности — [deploy.md](deploy.md).
- **lead_handler** (`deploy/sweb/`) — единственный канал персональных данных. Отдельный от `src/` пакет на стандартной библиотеке Python: не импортирует `src/`, работает как CGI на хостинге и как локальный сервер `serve`.
- **content → ai_landing** — факты в markdown; HTML — витрина. При расхождении побеждает `content/`.

### Поток оценки ТЗ (S2a)

```
ТЗ (+ answers) → guard (редакция ТЗ и каждого answer_text, max_tz_chars / max_answers / max_answer_chars)
  → LLM profile facts → code derived + gate / type / hard nodes
  → composer (type template + tag rules → units) [legacy: blocks/items]
  → stack → score_units (R1–R4) → questions
  → KpDocument + plain-text КП
  → EstimateResult (CLI JSON + kp_text)
```

Отказ (`decline`): gate v5 / не ИИ / запрещённый стек / illegal — без цены. КП HTML и виджетный раунд уточнений — S2b; Phase 2 — research+search.

## Потоки данных

**Страницы.** Браузер открывает статику на RU-хостинге.

**Шапка и подвал.** На статическом хостинге нет шаблонизатора: каждая страница держит пустые слоты `#site-header` / `#site-footer` и `js/layout.js`, который подгружает `/partials/header.html` и `/partials/footer.html`. Меню одно на все страницы, в том числе пункт «Оценить ТЗ».

**Виджет.** Есть на **каждой** странице: перед `</body>` подключены `js/layout.js`, затем `js/config.js` → `js/pd_redact.js` → `js/widget.js` (на `lead.html` ещё `lead_form.js`, на `estimate.html` — `estimate.js`). Разметки виджета в HTML нет — `widget.js` строит её сам (`div.widget#site-widget`, классы в `components.css`). Состав: заголовок, сообщения, ссылка «Как мы обрабатываем данные» на `/policy.html#chat` над полем ввода (полный текст про маскировку — в политике, D-029), поле ввода (класс `ym-disable-keys` — Метрика его не записывает), кнопки «Оценить ТЗ» и «Оставить заявку». Контакты Telegram/Email в виджете не дублируются. Адрес API и лимит длины — `js/config.js` (для хостинга адрес подставляет `build_sweb_bundle.sh --api-base`). Ответ бота выводится только как текст; ссылками становятся лишь `[текст](/путь)` (та же вкладка) и `[текст](https://…)` (новая вкладка). Тексты виджета — `content/site/widget.md` (переносятся в JS вручную).

`sessionStorage` вкладки:

| Ключ | Что |
|------|-----|
| `ps_chat_session_v1` | `session_id` от сервера |
| `ps_widget_history_v1` | последние 40 реплик для показа на других страницах (уже замаскированные) |
| `ps_chat_miss_v1` | `{miss_id, session_id, question}` — вопрос без ответа, ожидающий отправки через форму |

«Оценить ТЗ» (меню и чат) открывает `/estimate.html`. Форма маскирует текст и шлёт `POST {apiBase}/estimate` с `{mode:"mock", tz_text, session_id?}` (в проде Caddy → mock :8081). Mock игнорирует содержание ТЗ и возвращает шаблонное `message`. Полный демо-оценщик: `http://193.228.139.99:8888/`. Ошибка — дружелюбная фраза. Локально без path-split запрос уходит на тот же `apiBase`, что и чат, и без маршрута `/estimate` покажет ошибку — для smoke используйте curl на `:8081` или временный Caddy (см. [quickstart.md](quickstart.md)).

**Чат (EU, процесс chat).** Виджет маскирует ПД и шлёт `POST /chat {message, session_id?}` — только новое сообщение, историю держит сервер:

1. IP клиента (`ip.source`) → проверка размера (пустое / длиннее лимита — без учёта в лимите) → дневной лимит → повторная маскировка ПД на сервере;
2. классификатор: `off_topic` (шаблон отказа) / `own_project` (совет нажать «Оценить ТЗ») / `site_kb`;
3. для `site_kb` — поиск в KB и ответ модели строго по найденным записям; нет ответа → шаблон, `miss_id` и запись в журнал промахов, виджет показывает кнопку «Отправить вопрос владельцу»: сохраняет `ps_chat_miss_v1` и открывает `/lead.html` в той же вкладке, где `lead_form.js` подставляет вопрос в поле «Коротко о задаче» (можно изменить);
4. после успешной отправки формы `lead_form.js` только очищает `ps_chat_miss_v1` — **без** вызова EU.

Ошибки API в виджете: `empty` / `too_long` — подсказка под сообщениями; `limit_chat` — «Лимит сообщений на сегодня исчерпан» + кнопка заявки; `provider_unavailable` / `internal` / `invalid` / нет связи — «Сейчас не получается ответить» + кнопка заявки и контакты.

Что где хранится:

| Данные | Где | Сколько |
|--------|-----|---------|
| История диалога (маскированный текст) | память процесса chat, по `session_id` | до 40 сообщений, ~2 ч с последнего сообщения; теряется при рестарте |
| Счётчики лимитов | память, ключ — хеш IP с солью дня | до полуночи (Москва) |
| Вопросы без ответа (маскированные) | `data/traces/kb_miss/YYYY-MM-DD.jsonl` (файлы 600) | 30 дней, чистит `scripts/maintenance/prune_traces.py` |
| Логи приложения | stderr | только метаданные: маршрут, статус, время, intent/kind/action, токены, модель, версия промпта |

В журнале промахов нет `session_id`, IP и хеша IP, строк `form_sent`. IP не пишется никуда.

**Заявка.** Кнопка «Оставить заявку» (шапка каждой страницы и виджет) → `lead.html` → `POST /lead` на тот же домен → `.htaccess` → `lead.cgi` → `lead_handler`:

1. проверка Origin (только адрес сайта, только HTTPS в `prod`), honeypot и времени заполнения (боты получают «успех» без отправки);
2. согласие и поля (телефон обязателен, нормализуется в `+7…`; email / Telegram / MAX / имя / сообщение — по желанию);
3. дневной лимит по хешу IP с солью дня (сам IP не сохраняется);
4. письмо «Заявка #ID с сайта» через SMTP Яндекса владельцу; при сбое — файл в очереди `state/spool/` (600), повтор при следующих заявках или по cron, удаление через 14 дней;
5. ответ: JSON для JS (`lead_id`) или переход на `thanks.html` без JS.

Журнал `state/meta.log` содержит только метаданные (время, ID, исход, класс ошибки). На EU-бэкенд персональные данные не попадают.

## Деплой EU-бэкенда (статус)

В репозитории: `Dockerfile`, `compose.yaml` (локально chat + mock; на VPS chat + Caddy, profile `vps`), `Caddyfile` (API + каталог на IP). Mock на VPS — отдельная папка `/root/kp_estimate`. Из compose каталога сервис Caddy убирается, приложение каталога остаётся upstream. Локально: `scripts/dev/run.sh` (chat :8080) и `python scripts/mock_estimate/server.py` (:8081). Prod `ip.source: trusted_proxy`, диапазон Docker `172.16.0.0/12`. Чеклист — [deploy.md](deploy.md) § «Бэкенд ассистента (EU)».

## Открытые вопросы реализации

HITL: вычитка шаблонов бота и виджета; вебвизор Метрики пока выключен; уточнение `ip.trusted_proxies` на живом VPS при странных лимитах. Политика и согласие опубликованы; чат по умолчанию идёт в OpenAI. Боевой архив собирается без `--noindex`.
