# Архитектура

Краткое описание **реализованной** системы для людей. Проектный замысел агентов — в `agent_docs/plans/` (сюда не копируем).

## Назначение

Маркетинговый лендинг + (позже) ассистент и оценщик ТЗ. В S0: каркас бэкенда (`core`, `llm`, `guard`, `GET /health`) и статический сайт с двумя кейсами. Заявки через CRM Битрикс24 — на следующих этапах; чат не собирает контакты.

## Структура проекта

```
src/
  core/              # settings, YAML load, metadata-only logging
  llm/               # OpenAI-совместимый клиент, реестр, prompts/
  guard/             # редакция ПД
  api/               # FastAPI: пока только GET /health
config/llm/          # providers.yaml + task YAML (smoke_chat → qwen-flash)
content/
  cases/             # SSOT кейсов (order-scout, site-assistant)
  faq/               # FAQ
  site/              # контакты, виджет-блёбр, черновики policy/consent
ai_landing/
  css/
    base.css         # токены / reset
    layout.css       # оболочка страницы
    components.css   # кнопки, карточки, виджет
    pages/           # home, case, faq
  js/                # widget + pd_redact
  cases/             # HTML-витрина кейсов
dev/
  site_check/        # проверка лендинга на секреты / CDN / inline style
tests/
  unit/ live/ fixtures/
scripts/dev/         # env, test, lint, typecheck, check, run
data/                # индекс аналогов, eval, traces (часть в gitignore)
docs/                # спеки; CSV аналогов — конфиденциально
manuals/             # эта документация
agent_docs/          # планы и инструкции агентов
```

## Модули и границы (S0)

- **core** — настройки из env; загрузка YAML; логи без тел сообщений пользователя.
- **llm** — фабрика по имени задачи; провайдер и модель только из `config/llm/`; нет ключа → ошибка при создании клиента.
- **guard** — плейсхолдеры `[TYPE_REDACTED]` (PHONE, EMAIL, TELEGRAM, NUMERIC_ID); те же правила в `ai_landing/js/pd_redact.js`.
- **api** — liveness `GET /health`. Маршруты chat/estimate/Bitrix — позже.
- **content → ai_landing** — факты в markdown; HTML — витрина. При расхождении побеждает `content/`.

## Потоки данных

S0: браузер открывает статику; API отвечает только health. Виджет хранит **уже отредактированную** историю в `sessionStorage`; живой чат — S1.

## Открытые вопросы реализации

HITL: финальные policy/consent/FAQ; подтверждение счётчика Метрики; опционально домен для демо Case B; опционально операционные цифры для Case A.
