# Быстрый старт

Коротко: бэкенд, статический лендинг и форма заявки локально.

## Требования

- Python 3.11+ через `uv`
- Для live smoke — `QWEN_API_KEY` в окружении (см. `.env.example`)

## Установка

```bash
source scripts/dev/env.sh
uv sync --locked
```

## Офлайн-проверки

```bash
scripts/dev/check.sh
```

Внутри: ruff, mypy, bandit (по `src/`, `dev/`, `deploy/sweb/`), pytest (без `live` и `live_mail`), `python -m dev.site_check`.

По отдельности: `scripts/dev/test.sh`, `lint.sh`, `typecheck.sh`.

## API

```bash
scripts/dev/run.sh
# http://127.0.0.1:8080/health → {"status":"ok"}
```

Режим задаёт `APP_ENV` (по умолчанию `dev`: CORS открыт). Параметры режима — `config/app.yaml`. `APP_ENV=prod` без `site_origin` в профиле `prod` — бэкенд не стартует (так и задумано).

`run.sh` запускает uvicorn с `--no-access-log` и одним процессом: сессии и лимиты живут в памяти, а свой access-лог пишет только метод, маршрут, статус и время (без IP). При старте в логе строка `kb_loaded {...}` — сколько записей базы знаний загружено.

Для ответов чата нужен `QWEN_API_KEY` в `.env`. Без ключа бэкенд стартует (предупреждение `llm_task_not_ready`), но `POST /chat` отвечает `503 provider_unavailable`.

Пример запроса:

```bash
curl -s http://127.0.0.1:8080/chat \
  -H 'Content-Type: application/json' \
  -d '{"message": "Сколько стоит помощник для сайта?"}'
# → {"reply": "...", "intent": "site_kb", "kind": "faq", "action": null, "chat_left": 19, "session_id": "..."}

# следующий вопрос в той же сессии
curl -s http://127.0.0.1:8080/chat -H 'Content-Type: application/json' \
  -d '{"message": "а сроки?", "session_id": "<session_id из прошлого ответа>"}'

# после промаха (action = "feedback_form", есть miss_id) — отметка отправки формы
curl -s -X POST http://127.0.0.1:8080/chat/miss/<miss_id>/form_sent \
  -H 'Content-Type: application/json' -d '{"session_id": "<session_id>"}'
# → {"ok": true}
```

`session_id` в логе API по умолчанию не пишется (D-004). Для отладки поставьте `chat.log_session_id: true` в профиле `dev` файла `config/app.yaml` — строки `chat_turn` получат поле `session_id`; верните `false` после отладки (в `prod` с `true` бэкенд не стартует). Сам id сессии виден и без этого — в ответе `POST /chat` и в `sessionStorage` (`ps_chat_session_v1`).

Вопросы без ответа в базе знаний — `data/traces/kb_miss/ГГГГ-ММ-ДД.jsonl` (одна строка JSON на промах, плюс строки `form_sent`; вопрос уже замаскирован). Каталог в gitignore; после локальных проверок перенесите его в `.trash/`.

## API + лендинг вместе (чат локально)

Два терминала (оба после `source scripts/dev/env.sh`):

```bash
# 1 — EU-бэкенд чата
scripts/dev/run.sh                                        # http://127.0.0.1:8080
# 2 — лендинг + форма заявки
cd deploy/sweb && uv run --locked python -m lead_handler serve   # http://127.0.0.1:5500
```

Откройте любую страницу на `http://127.0.0.1:5500/` (главная, кейсы, FAQ, форма…) и нажмите «Чат» в правом нижнем углу. Виджет обращается к API по адресу из `ai_landing/js/config.js` (`http://127.0.0.1:8080`; в `dev` CORS открыт). Адрес сайта нужен именно `:5500`, а не открытие файла с диска: ссылки виджета идут от корня сайта (`/lead.html`, `/policy.html`).

Что проверить:

1. Предупреждение о ПД над полем ввода и ссылка «Как мы обрабатываем данные» → `/policy.html`.
2. Сообщение с телефоном или email → на экране и в запросе уже метка `[PHONE_REDACTED]` / `[EMAIL_REDACTED]`, под сообщениями — заметка о замене.
3. Ответ со ссылками: ссылки на страницы сайта открываются в той же вкладке, внешние — в новой.
4. Вопрос про свой проект → подсвечивается кнопка «Оценить ТЗ»; сама кнопка показывает текст-заглушку и ничего не отправляет.
5. Вопрос, которого нет в базе → кнопка «Отправить вопрос владельцу» → `lead.html` с подставленным (замаскированным) вопросом в поле «Коротко о задаче» и заметкой «Вопрос из чата подставлен». После отправки формы `lead_form.js` один раз вызывает `POST /chat/miss/{miss_id}/form_sent` (в логе API — строка `access` с маршрутом `/chat/miss/{miss_id}/form_sent`), а в `data/traces/kb_miss/ГГГГ-ММ-ДД.jsonl` появляется строка `form_sent`. Данные формы в EU-бэкенд не уходят.
6. Ошибки: API остановлен или нет ключа LLM → «Сейчас не получается ответить» + кнопка заявки и контакты; лимит за день → «Лимит сообщений на сегодня исчерпан» + кнопка заявки.

Ключи `sessionStorage` вкладки: `ps_chat_session_v1` (id сессии), `ps_widget_history_v1` (последние 40 реплик, уже замаскированные), `ps_chat_miss_v1` (вопрос, ожидающий отправки через форму). Начать диалог заново — закрыть вкладку.

Как форма ведёт себя без настоящего пароля почты — в следующем разделе. После проверок перенесите `data/traces/` и `deploy/sweb/state/` в `.trash/`.

## Лендинг и форма заявки (одной командой)

Обработчик формы умеет сам раздавать `ai_landing/` и принимать `POST /lead` на одном адресе — как на хостинге.

1. Один раз создайте `deploy/sweb/.env` из `deploy/sweb/.env.example` (делает владелец; файл не в git): `APP_ENV=dev`, ящик отправителя, пароль приложения Яндекса, ящик получателя.
2. Запуск:
   ```bash
   source scripts/dev/env.sh
   cd deploy/sweb && uv run --locked python -m lead_handler serve
   ```
3. Откройте `http://127.0.0.1:5500/lead.html`, отправьте заявку — письмо «Заявка #… с сайта» придёт на `LEAD_MAIL_TO`.

Без настоящего пароля (или если почта недоступна) форма всё равно отвечает «Спасибо», а заявка ложится в очередь `deploy/sweb/state/spool/` (в gitignore; содержит ПД — после проверок перенесите каталог `state/` в `.trash/`).

Проверка с фейковыми значениями, не трогая `deploy/sweb/.env`: положите фейковый файл в `.cache/` (например, `.cache/lead_fake.conf` с `LEAD_SMTP_HOST=127.0.0.1`, `LEAD_SMTP_PORT=9`) и запустите с `LEAD_ENV_FILE=/полный/путь/.cache/lead_fake.conf`.

Другие команды обработчика (из `deploy/sweb/`):

| Команда | Что делает |
|---------|-----------|
| `uv run --locked python -m lead_handler selftest` | Какие ключи заданы (только имена), профиль, доступен ли каталог `state/` |
| `uv run --locked python -m lead_handler selftest --send` | То же + письмо «Проверка доставки #…» без ПД |
| `uv run --locked python -m lead_handler flush` | Дослать заявки из очереди |

Живая проверка почты (только владелец, нужен настоящий `deploy/sweb/.env`):

```bash
uv run --locked pytest tests/live/test_lead_mail.py -m live_mail
```

Только статика, без формы:

```bash
cd ai_landing && python -m http.server 5500
# http://127.0.0.1:5500/
```

Проверка сайта: `uv run --locked python -m dev.site_check`.

Контент-SSOT: `content/` — сначала править markdown, затем HTML.

## Оценка ТЗ (S2a CLI)

Нужен `QWEN_API_KEY` и сеть (live-вызовы профиля / блоков / позиций). Офлайн без ключа конвейер не проходит — для проверки формул см. scratch под `data/tmp/estimator_smoke/` у разработчика.

```bash
source scripts/dev/env.sh
# вариант 1
scripts/estimator/estimate.sh --tz path/to/tz.txt --policy defer_in_kp --out /tmp/estimate.json
# вариант 2
uv run --locked python -m dev.eval estimate --tz path/to/tz.txt --answers answers.json --out out.json
# composer (default) + КП текст
uv run --locked python -m dev.eval estimate --tz path/to/tz.txt --fake-llm \
  --pipeline composer --kp-out /tmp/kp.json --kp-text-out /tmp/kp.txt
# judge (eval only)
uv run --locked python -m dev.eval kp-judge --tz-list tests/fixtures/estimator/kp_samples --fake-llm
```

Краткое резюме на русском печатается в stdout (тип, число юнитов, `price_ru`/`term_ru`; часы — только с `--verbose-hours`). Полный `EstimateResult` — в `--out`. Legacy blocks/items: `--pipeline legacy`. HTTP `/estimate` — в S2b.

## Индекс аналогов и калибровка (S2a, live)

Нужны `QWEN_API_KEY` и сеть. CSV `docs/output.csv` конфиденциален: тексты только в игнорируемых `data/eval/work/estimator/` и `data/eval/results/estimator/`; в `data/analogs/index.jsonl` — без title/description/url.

```bash
source scripts/dev/env.sh

# 1) Профиль каждой строки CSV → индекс + отчёт (только счётчики)
scripts/estimator/live_batch.sh build-index
# то же: PYTHONPATH=src uv run --locked python -m dev.analogs_build build [--limit N] [--concurrency 4]

# 2) Выборка 55 задач + pre-label + CSV для проверки владельцем
scripts/estimator/live_batch.sh prelabel
# по шагам:
#   uv run --locked python -m dev.eval sample --n 55 --seed 42
#   uv run --locked python -m dev.eval prelabel --concurrency 4
#   uv run --locked python -m dev.eval review-export
# → data/eval/work/estimator/labels_review.csv (+ labels_review_values.md)

# 3) После правок владельца в CSV:
uv run --locked python -m dev.eval review-import
# → labels_frozen.jsonl

# 4) Прогон оценщика 3× и отчёт (после заморозки меток)
scripts/estimator/live_batch.sh eval-run
# или: uv run --locked python -m dev.eval run --runs 3
#      uv run --locked python -m dev.eval report --run-id <id>
```

Офлайн-дымок без ключа (синтетический CSV, фейковый LLM): флаги `--fake-llm` у `analogs_build build` / `dev.eval` — только для разработки, не по умолчанию.

## Выкладка на хостинг sweb (коротко)

Подробности, проба хостинга и типовые проблемы — в [deploy.md](deploy.md).

1. Соберите архив:
   ```bash
   scripts/deploy/build_sweb_bundle.sh --noindex
   # → data/tmp/sweb_bundle.zip
   ```
2. **Загрузите сайт.** Положите `data/tmp/sweb_bundle.zip` в папку `agents-lab_ru/` (не в `public_html`) и распакуйте его там с заменой файлов. Проверьте, что `lead_app/` лежит рядом с `public_html/`, затем удалите архив с хостинга.
3. **Права:** `public_html/lead.cgi` — 755.
4. **Секреты.** Создайте файл `lead_app/.env` с правами 600 (при обновлении сайта он сохраняется — архив его не содержит):
   ```
   APP_ENV=prod
   LEAD_SMTP_USER=vladimirpyatnitskij@yandex.ru
   LEAD_SMTP_PASSWORD=<пароль приложения>
   LEAD_MAIL_TO=vpyatnitsky@yandex.ru
   LEAD_SITE_ORIGIN=http://agents-lab.ru.swtest.ru
   LEAD_REQUIRE_HTTPS=false
   ```
   Последние две строки временные — пока нет HTTPS. `APP_ENV=prod` обязателен: с `dev` форма на хостинге отвечает «Форму не удалось отправить с этой страницы».
5. **Проверьте форму.** Откройте `http://agents-lab.ru.swtest.ru/lead.html`, введите свой телефон, отметьте согласие и отправьте. Должно открыться «спасибо», а на почту прийти письмо «Заявка #… с сайта».

## Live LLM

```bash
scripts/dev/test_live.sh
```

Нужны сеть и `QWEN_API_KEY`. Задача `smoke_chat` бьёт в `qwen-flash`.

## Типовые ошибки

| Симптом | Что проверить |
|---------|----------------|
| `Missing API key … QWEN_API_KEY` | Ключ в env / `.env` |
| `POST /chat` → `503 provider_unavailable`, в логе `llm_task_not_ready` / `llm_not_configured` | Нет ключа провайдера или сломан task YAML; в логе — имя задачи и тип ошибки |
| Бэкенд не стартует: `duplicate KB id` / `bad front matter` / `missing or empty sections` | Ошибка в `content/` (дубль id, битый YAML, нет раздела в `content/site/assistant.md`) — путь в сообщении |
| `AppConfigError: APP_ENV=prod requires a non-empty site_origin` | Заполнить `site_origin` в `config/app.yaml` (профиль `prod`) или работать в `dev` |
| `site_check` ругается на `style=` | Убрать inline styles, вынести в CSS |
| `serve: refused — APP_ENV=prod` | `serve` только для `dev`: уберите `APP_ENV=prod` из `deploy/sweb/.env` / окружения |
| Форма локально: «Форму не удалось отправить с этой страницы» | Открывайте именно `http://127.0.0.1:5500` или `http://localhost:5500` |
| Форма локально: «Форма временно недоступна» | `selftest` покажет, какого ключа не хватает |
