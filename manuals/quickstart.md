# Быстрый старт

Коротко: бэкенд и статический лендинг локально.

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

Внутри: ruff, mypy, bandit, pytest (`not live`), `python -m dev.site_check`.

По отдельности: `scripts/dev/test.sh`, `lint.sh`, `typecheck.sh`.

## API

```bash
scripts/dev/run.sh
# http://127.0.0.1:8080/health → {"status":"ok"}
```

## Лендинг

Каталог `ai_landing/` (в gitignore этого репо). Открыть статикой, например:

```bash
cd ai_landing && python -m http.server 5500
# http://127.0.0.1:5500/
```

Проверка сайта: `uv run --locked python -m dev.site_check`.

Контент-SSOT: `content/` — сначала править markdown, затем HTML.

## Live LLM

```bash
scripts/dev/test_live.sh
```

Нужны сеть и `QWEN_API_KEY`. Задача `smoke_chat` бьёт в `qwen-flash`.

## Типовые ошибки

| Симптом | Что проверить |
|---------|----------------|
| `Missing API key … QWEN_API_KEY` | Ключ в env / `.env` |
| `site_check` ругается на `style=` | Убрать inline styles, вынести в CSS |
| CORS в браузере | Пока чата нет; позже — `CORS_ORIGINS` |
