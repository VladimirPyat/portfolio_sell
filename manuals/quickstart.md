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

## Архив для хостинга

```bash
scripts/deploy/build_sweb_bundle.sh --noindex
# → data/tmp/sweb_bundle.zip; загрузка — manuals/deploy.md
```

## Live LLM

```bash
scripts/dev/test_live.sh
```

Нужны сеть и `QWEN_API_KEY`. Задача `smoke_chat` бьёт в `qwen-flash`.

## Типовые ошибки

| Симптом | Что проверить |
|---------|----------------|
| `Missing API key … QWEN_API_KEY` | Ключ в env / `.env` |
| `AppConfigError: APP_ENV=prod requires a non-empty site_origin` | Заполнить `site_origin` в `config/app.yaml` (профиль `prod`) или работать в `dev` |
| `site_check` ругается на `style=` | Убрать inline styles, вынести в CSS |
| `serve: refused — APP_ENV=prod` | `serve` только для `dev`: уберите `APP_ENV=prod` из `deploy/sweb/.env` / окружения |
| Форма локально: «Форму не удалось отправить с этой страницы» | Открывайте именно `http://127.0.0.1:5500` или `http://localhost:5500` |
| Форма локально: «Форма временно недоступна» | `selftest` покажет, какого ключа не хватает |
