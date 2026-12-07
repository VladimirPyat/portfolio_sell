# Оглавление (manuals)

Документация для людей. Язык — русский. Агентские планы и контракты — в `agent_docs/` (сюда не ссылаемся).

## База

| Документ | О чём |
|----------|--------|
| [architecture.md](architecture.md) | Модули, границы, потоки данных (чат + оценщик ТЗ), дерево проекта |
| [configuration_guide.md](configuration_guide.md) | Env и конфиги: режимы, чат/KB, estimate, estimator/pricing/analogs, LLM-задачи, форма заявки, Метрика |
| [quickstart.md](quickstart.md) | API чата, лендинг, форма заявки; CLI `estimate` для ТЗ |
| [deploy.md](deploy.md) | RU-хостинг sweb (сайт + форма); EU VPS: clone, chat, mock в отдельной папке, общий Caddy этого репо, остановка Caddy каталога, TLS |
| [manual_testing.md](manual_testing.md) | HITL: проба хостинга, заявки, чат, оценщик; § S3a — DNS/TLS/mock estimate |

Корень репозитория: [README.md](../README.md).

## Не заводим сейчас

`user_scenarios.md`, `ui_guide.md` — сценарии простые. Маркетинговая презентация — в конце; правило при необходимости из другого проекта.
