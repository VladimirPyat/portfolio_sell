# Руководство по конфигурации

Зачем и когда менять настройки. Полные схемы полей — в контрактах `agent_docs/contracts/`.

Принцип: **в env — только секреты и режим** (`APP_ENV`), всё остальное — в отслеживаемых конфигах по профилям `dev` / `prod`. Значения секретов никогда не попадают в YAML/JSON, HTML, логи, промпты или КП.

## Два env-файла

| Файл (не в git) | Шаблон (в git) | Для чего |
|-----------------|----------------|----------|
| `.env` в корне репозитория / рядом с compose (права **600**, обычный файл, не symlink) | `.env.example` | EU-бэкенд: режим + ключи LLM / поиска / мессенджера |
| `deploy/sweb/.env` локально; `lead_app/.env` на хостинге (права **600**, не symlink) | `deploy/sweb/.env.example` (на хостинге — `lead_app/env.example.txt`) | Обработчик формы заявки: режим + почта |

Если файл секретов есть, но права шире 0600 или это symlink, в `APP_ENV=prod` загрузка **отклоняется** (в диагностике — путь и reason, без значений). В `dev` допускается с пометкой; либо задайте `ALLOW_INSECURE_ENV_FILE=1`. Отсутствие файла нормально: достаточно переменных процесса.

### EU-бэкенд (`.env`)

| Имя | Назначение |
|-----|------------|
| `APP_ENV` | `dev` (локально, CORS открыт) или `prod` (CORS только `site_origin`). Иное значение — ошибка старта |
| `QWEN_API_KEY` | Ключ DashScope / Qwen (OpenAI-compatible); нужен для live smoke |
| `OPENAI_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY`, `NVIDIA_API_KEY`, `YANDEX_API_KEY` | Другие провайдеры, зарезервированы |
| `SERPER_API_KEY` | Поиск, пусто до S1+ |
| `TELEGRAM_BOT_TOKEN` | Уведомления (позже; только ID заявки) |

### Обработчик формы (`deploy/sweb/.env` / `lead_app/.env`)

| Имя | Назначение |
|-----|------------|
| `APP_ENV` | `dev` — локальные origin, HTTP разрешён; `prod` — только `site_origin`, только HTTPS |
| `LEAD_SMTP_USER` | Ящик-отправитель (Яндекс), он же From |
| `LEAD_SMTP_PASSWORD` | **Секрет.** Пароль приложения Яндекса (тип «Почта») |
| `LEAD_MAIL_TO` | Куда приходят заявки — адрес с сайта (`content/site/contacts.md`) |
| `LEAD_<КЛЮЧ>` (необязательно) | Переопределение любого ключа `lead_config.json` на конкретном хостинге, например `LEAD_SMTP_PORT=587`, `LEAD_SITE_ORIGIN=https://agents-lab.ru`, `LEAD_REQUIRE_HTTPS=false`. Тип приводится к типу ключа (число, `true`/`false`, список через запятую) |
| `LEAD_ENV_FILE` (переменная процесса) | Путь к другому env-файлу вместо `<каталог приложения>/.env` — для локальных проверок с фейковыми значениями |

Без любого из трёх `LEAD_SMTP_*`/`LEAD_MAIL_TO` форма отвечает «временно недоступна», а в журнал пишется `config_missing` с именем ключа (без значения). Переменные процесса важнее значений из файла.

### Mock estimate (`scripts/mock_estimate/`)

Отдельный процесс (не FastAPI). Env (опционально):

| Имя | По умолчанию | Назначение |
|-----|--------------|------------|
| `MOCK_ESTIMATE_PORT` | `8081` | Порт HTTP |
| `MOCK_ESTIMATE_HOST` | `127.0.0.1` | Адрес bind; в Docker compose — `0.0.0.0` |
| `MOCK_CORS_ORIGINS` | www + apex + localhost | Allowlist Origin; `*` — отражать любой |
| `MOCK_ESTIMATE_LIMIT_PER_DAY` | `1` | Сколько успешных/принятых `POST /estimate` на клиента в сутки; `0` — без лимита. При превышении: HTTP 429 `{error:"limit"}` |
| `MOCK_ESTIMATE_FORCE_ERROR` | пусто | Непустое значение: каждый валидный запрос падает с HTTP 500 `{error:"error", message}`. `1` / `true` — текст по умолчанию |

Локально процесс слушает `:8081`. На VPS тот же скрипт копируют в `/root/kp_estimate` и запускают контейнером `kp-mock` во внутренней сети; Caddy отдаёт туда `/estimate*`. Остановка mock не трогает chat.

## `config/app.yaml` — режимы EU-бэкенда

Профили `dev` и `prod`, выбираются `APP_ENV`:

| Ключ | Когда менять |
|------|--------------|
| `log_level` | Нужна диагностика (`DEBUG`) — временно |
| `chat_limit_per_day`, `estimate_limit_per_day` | Лимиты демо на IP-хеш в сутки (по умолчанию 20 и 1) |
| `cors_origins` | `dev`: `["*"]` (без cookies). `prod`: полный allowlist CORS — **оба** `https://www.agents-lab.ru` и `https://agents-lab.ru` |
| `site_origin` | `prod`: канонический адрес лендинга (`https://www.agents-lab.ru`). Пусто в `prod` → бэкенд **не стартует**. Не схлопывает CORS к одному origin — смотрите `cors_origins` |

`chat_limit_per_day` должен быть ≥ 1; `estimate_limit_per_day: 0` — без лимита (для оценщика ТЗ, S2).

Разделы чата (S1), одинаковые в `dev` и `prod`. Неверное значение (неизвестный часовой пояс, `ip.source: ru_proxy_hash`, размер < 1, лишний ключ) — бэкенд не стартует, в ошибке назван ключ.

| Ключ | Что значит | По умолчанию |
|------|------------|--------------|
| `limits.day_timezone` | Когда «начинаются новые сутки» для лимитов, соли IP-хеша и имени файла журнала промахов | `Europe/Moscow` |
| `chat.max_message_chars` | Максимум символов в сообщении (длиннее → ошибка `too_long`, не учитывается в лимите) | 1000 |
| `chat.history_max_messages` | Сколько сообщений сессии хранится на сервере | 40 |
| `chat.session_ttl_minutes` | Через сколько минут тишины сессия забывается | 120 |
| `chat.max_sessions` | Предел сессий в памяти; сверх — вытесняется давно молчащая | 2000 |
| `chat.classifier_window_messages` | Сколько прошлых сообщений видит классификатор | 2 |
| `chat.answer_window_messages` / `answer_window_chars` | Окно истории для отвечающей модели (сообщений / символов) | 10 / 4000 |
| `chat.miss_registry_ttl_minutes` | TTL внутренней гигиены miss_id в памяти (маршрута `form_sent` больше нет) | 1440 |
| `chat.log_session_id` | Только для отладки: добавляет `session_id` в строку лога `chat_turn`. В профиле `prod` приложение с `true` не стартует | `false` |
| `kb.content_dir` | Откуда читать базу знаний (относительно корня репозитория) | `content` |
| `kb.max_entries` / `max_related` | Сколько записей и связанных возражений отдавать модели | 6 / 4 |
| `kb.max_context_chars` | Предел контекста KB для модели (лишнее отбрасывается с конца) | 8000 |
| `kb.lead_form_path` | Куда ведёт ссылка `#lead-form` из контента | `/lead.html` |
| `ip.source` | Откуда брать IP для лимитов (см. ниже) | `direct` |
| `ip.trusted_proxies` / `ip.proxy_header` | Доверенные прокси (адреса или сети) и заголовок с цепочкой адресов | `[]` / `X-Forwarded-For` |
| `traces.dir` | Каталог журналов (относительно корня репозитория) | `data/traces` |
| `traces.kb_miss_enabled` | Писать ли журнал вопросов без ответа | `true` |
| `traces.retention_days` | Срок хранения журнала промахов, дней (использует скрипт чистки) | 30 |

Режимы `ip.source`:

- `direct` — адрес соединения (локально и при прямом доступе браузера к API).
- `trusted_proxy` — за своим прокси (Caddy на VPS): если соединение пришло от адреса из `ip.trusted_proxies`, берётся самый правый адрес из `ip.proxy_header`, который не является доверенным прокси; подставной заголовок от чужого адреса игнорируется. В prod кроме loopback разрешён Docker-диапазон `172.16.0.0/12`: контейнер chat видит Caddy в bridge-сети, не на `127.0.0.1`.
- `ru_proxy_hash` — зарезервировано (чат через RU-хостинг); в S1 не реализовано, бэкенд с ним не стартует.

Срок хранения журнала промахов указан в политике ПД (30 дней). Меняете `traces.retention_days` — меняйте и текст политики.

### `estimate` (S2a)

Одинаково в `dev` и `prod`. Неверное значение (неизвестный литерал, `votes` не 1/3, размер < 1) — бэкенд не стартует.

| Ключ | Что значит | По умолчанию |
|------|------------|--------------|
| `clarification_policy` | `ask_now` — вопросы после оценки; `defer_in_kp` — сразу в «открытые» | `ask_now` |
| `output_format` | формат КП с S2b: `html_blank` / `plain_text` | `html_blank` |
| `max_clarification_rounds` | сколько раундов ответов (сайт: 1) | 1 |
| `max_tz_chars` | максимум символов ТЗ | 12000 |
| `max_answers` | максимум ответов на уточнения в одном запросе | 40 |
| `max_answer_chars` | максимум символов одного `answer_text` | 2000 |
| `max_parallel_items` | параллельные вызовы `estimate_items` | 6 |
| `votes` | 1 или 3 (majority по фактам профиля) | 1 |
| `pipeline` | `composer` (default) или `legacy` (blocks/items) | `composer` |
| `config_dir` | корень YAML оценщика (`estimator/`, `pricing/`, `analogs/`) | `config` |

## `config/estimator/`

| Файл | Назначение |
|------|------------|
| `types.yaml` | 7 типов + `free`, скелеты юнитов, теги, hard-node / kp_mode rules |
| `normalize_policy.yaml` | caps, code-added unit keys, channel/UI/deploy maps (EST-002) |
| `risks.yaml` | закрытый каталог рисков КП + пороги |
| `profile.yaml` | legacy task_types + словари фактов, пороги load, defaults, GPU-правило |
| `questions.yaml` | `min_price_impact`, `max_per_round` (6), `arch_priority`, тексты вопросов |
| `blocks.yaml` | **deprecated default** — LLM-виды блоков для `--pipeline legacy` |
| `stack_catalog.yaml` | правила стека (draft; match по item_key / unit key) |

## `config/pricing/`

| Файл | Назначение |
|------|------------|
| `units.yaml` | каталог юнитов (уникальные keys, anchors / base_hours, rate_class R1–R4\|org_*) |
| `rates.yaml` | legacy `rate`/`k_agent` + composer `rate_classes`, `risk_reserve`, `prep_hours`, buffer, rounding |
| `catalog.yaml` | **deprecated default** — позиции blocks/items для legacy |

Калибровка владельца: правите `rate` / `k_agent` / нормы в `catalog.yaml` и добавляете строку в `changelog:` соответствующего файла (без автоподгона).

## `config/analogs/analogs.yaml`

| Ключ | Смысл |
|------|--------|
| `index_path` | Путь к `index.jsonl` (относительно корня репозитория) |
| `top_k` | Сколько похожих строк брать в агрегаты |
| `family_fallback` | Если в категории пусто — искать по `family` типа задачи |
| `selfcheck.max_ratio` / `min_responses` | Флаг `above_market`, если цена выше медианы аналогов |
| `confidence.*` | Пороги high / medium по числу похожих и сумме откликов |

Индекс `data/analogs/index.jsonl` собирает `python -m dev.analogs_build build` (поля: `id`, `ai_scope`, `category`, `family`, `tags[]`, `budget_max`, `timeline_max_days`, `responses` — **без текста**). Нет файла → оценка всё равно считается (`confidence=low`).

### Калибровка (владелец)

1. Заморозить метки (`review-import` после правки `labels_review.csv`).
2. `scripts/estimator/live_batch.sh eval-run` → `data/eval/results/estimator/<run_id>/report.md`.
3. Смотреть доли price/days в полосе [0.5, 1.1] × `budget_max` / `timeline_max_days` (до `min_project_price`, поле `price_mid_raw`), по категориям и доле часов по семействам блоков.
4. Править `config/pricing/rates.yaml` (`rate`, `k_agent`, …) и/или нормы в `catalog.yaml`; **обязательно** добавить строку в `changelog:` того файла.
5. Повторить `eval-run` и сравнить отчёты (в отчёте — снимок rate / k_agent / голова changelog).

## `deploy/sweb/lead_config.json` — обработчик формы

Профили `dev` / `prod`, оба содержат все ключи:

| Ключ | По умолчанию | Когда менять |
|------|--------------|--------------|
| `smtp_host`, `smtp_port` | `smtp.yandex.ru`, `465` | Хостинг закрыл 465 → `587` (STARTTLS) |
| `smtp_timeout_s` | 10 | Медленная сеть хостинга |
| `limit_per_day` | 3 | Заявок с одного IP-хеша в сутки |
| `min_fill_seconds`, `max_form_age_hours` | 3, 24 | Окно времени заполнения формы (защита от ботов). Быстрее 3 с или страница открыта больше суток — заявка молча отбрасывается |
| `spool_retention_days` | 14 | Сколько хранить неотправленную заявку (обязательно согласовать с политикой ПД) |
| `spool_max_files` | 100 | Предел очереди; дальше форма отвечает «временно недоступна» |
| `flush_batch` | 5 | Сколько заявок из очереди досылать при каждой новой отправке формы |
| `allowed_origins` | dev: `http://127.0.0.1:5500`, `http://localhost:5500` | Только локально |
| `site_origin` | prod: `https://agents-lab.ru` | Один канонический адрес формы. `www` перенаправляется на него в `.htaccess` |
| `require_https` | dev `false`, prod `true` | `false` только если хостинг не сообщает скрипту про HTTPS (см. пробу) |
| `name_max`, `message_max`, `contact_max`, `email_max` | 80, 1000, 64, 254 | Длины полей; держите в согласии с `maxlength` в `lead.html` |
| `phone_digits_min`, `phone_digits_max` | 10, 15 | Допустимое число цифр телефона |
| `max_body_bytes` | 16384 | Предел размера запроса |
| `state_dir` | `state` | Каталог очереди/счётчиков/журнала, относительно каталога приложения (или абсолютный путь) |
| `log_level` | `INFO` | `WARNING` — писать в журнал меньше |

## `config/llm/`

### `providers.yaml`

Реестр: `base_url`, `default_model`, `api_key_env`, словарь ролей моделей.

Для Qwen:

- **flash** → `qwen-flash` — smoke и чат-ассистент
- **plus** → `qwen-plus` — тяжёлый разбор ТЗ/КП (S2+)

Эндпоинт в S0: `https://dashscope-intl.aliyuncs.com/compatible-mode/v1`
(регион intl; Beijing `dashscope.aliyuncs.com` с этой машины/прокси не открывался).
При смене региона правьте только `config/llm/providers.yaml`.

### Task YAML

Пример `smoke_chat.yaml`: provider, model, temperature, retries, timeout_s, max_tokens, файл промпта в `src/llm/prompts/`; необязательный `response_format: text | json_object` (по умолчанию `text`).

| Ключ | По умолчанию | Смысл |
|------|--------------|-------|
| `retries` | 3 | Сколько всего HTTP-попыток на один шаг при временных ошибках (5xx, 429, обрыв, таймаут). Встроенные повторы OpenAI SDK отключены, поэтому попыток ровно `retries` |
| `timeout_s` | 30 | Таймаут одного HTTP-запроса к провайдеру, секунды (> 0). Худший случай шага ≈ `retries × timeout_s` + паузы между попытками (1 с, 2 с …) |

| Задача | Для чего | Настройки |
|--------|----------|-----------|
| `assistant_classify.yaml` | Классификатор чата (оффтоп / свой проект / вопрос по сайту, теги) | `qwen-flash`, `temperature: 0`, `max_tokens: 200`, `timeout_s: 30`, `json_object`, промпт `assistant_classify_v1.md` |
| `assistant_answer.yaml` | Ответ по найденным записям KB | `qwen-flash`, `temperature: 0.3`, `max_tokens: 600`, `timeout_s: 30`, `json_object`, промпт `assistant_answer_v2.md` (v2: вопросы про VPN / обход блокировок всегда получают законный ответ из KB; v1 сохранён) |
| `estimate_profile.yaml` | Факты профиля ТЗ | `qwen-plus`, `temperature: 0`, `max_tokens: 2000`, `timeout_s: 90`, `json_object`, `estimate_profile_v1.md` |
| `estimate_blocks.yaml` | Виды блоков | `qwen-plus`, `temperature: 0`, `max_tokens: 800`, `timeout_s: 60`, `json_object`, `estimate_blocks_v2.md` |
| `estimate_items.yaml` | Позиции каталога на блок | `qwen-flash`, `temperature: 0`, `max_tokens: 1000`, `timeout_s: 60`, `json_object`, `estimate_items_v2.md` |
| `estimate_prelabel.yaml` | Dev pre-label (тот же schema/prompt, что profile) | `qwen-plus`, `timeout_s: 120` — владелец может сменить на более сильную модель |

Модель выбирается **только** конфигом задачи, не хардкодом в коде маршрутов. Версия промпта = имя файла (`assistant_answer_v1`) — видна в логах и журнале промахов; новый текст промпта → новый файл `_v2` и правка task YAML.

Перевод шага чата на OpenAI (резерв, когда владелец выберет модель):

1. В `providers.yaml` раскомментировать блок `openai` и вписать id модели вместо `TODO(owner)`.
2. В `assistant_classify.yaml` и/или `assistant_answer.yaml` поставить `provider: openai`, `model: <id>`.
3. Положить `OPENAI_API_KEY` в `.env`, перезапустить бэкенд.

Автоматического переключения при сбое провайдера нет: ошибка провайдера → ответ `provider_unavailable` («попробуйте позже»). Без ключа бэкенд стартует (в логе предупреждение `llm_task_not_ready`), но чат отвечает `provider_unavailable`.

## Чистка журнала промахов

```bash
uv run --locked python scripts/maintenance/prune_traces.py                 # сухой прогон: список и количество
uv run --locked python scripts/maintenance/prune_traces.py --apply         # удалить (только cron на сервере, S3)
uv run --locked python scripts/maintenance/prune_traces.py --dir <путь> --retention-days 30
```

По умолчанию каталог и срок — из `config/app.yaml` (`traces.dir`, `traces.retention_days`). Удаляются только `kb_miss/ГГГГ-ММ-ДД.jsonl` старше срока (по дате в имени), другие файлы не трогаются.

## Аналитика (Яндекс Метрика)

Счётчик `114902559` подключён на всех страницах через `ai_landing/js/metrika.js`. Вебвизор выключен (`webvisor: false`); карта кликов, отказ и переходы по ссылкам включены. Поля формы заявки помечены классом `ym-disable-keys`, сама форма — `ym-hide-content`. Поле чата и текст ТЗ тоже с `ym-disable-keys`. Номер счётчика публичный. Подтверждение Яндекс Вебмастера — файл `ai_landing/yandex_cd806f8af45ddc4f.html`; после выкладки он должен открываться по `https://agents-lab.ru/yandex_cd806f8af45ddc4f.html`.

## Лимиты демо

Счётчики EU-бэкенда — в памяти процесса (ключ — хеш IP с солью дня, IP не сохраняется), сбрасываются в полночь по `limits.day_timezone` и после рестарта (ожидаемо для MVP). Счётчики формы заявки — файлы в `state_dir`, сбрасываются раз в сутки (UTC).
