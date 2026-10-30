# Руководство по конфигурации

Зачем и когда менять настройки. Полные схемы полей — в контрактах `agent_docs/contracts/`; секреты — только в `.env` (имена — в `.env.example`).

## Переменные окружения

| Имя | Назначение | S0 |
|-----|------------|----|
| `QWEN_API_KEY` | Ключ DashScope / Qwen (OpenAI-compatible) | нужен для live smoke |
| `OPENAI_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY`, `NVIDIA_API_KEY`, `YANDEX_API_KEY` | Другие провайдеры | зарезервированы |
| `SERPER_API_KEY` | Поиск | пусто до S1+ |
| `TELEGRAM_BOT_TOKEN`, `BITRIX_EVENT_SECRET`, `BITRIX_WEBHOOK_URL` | Notify / Bitrix | пусто в S0 |
| `CORS_ORIGINS` | Список origin через запятую | для будущего CORS чата |
| `CHAT_LIMIT_PER_DAY`, `ESTIMATE_LIMIT_PER_DAY` | Лимиты | зарезервированы |
| `LOG_LEVEL` | Уровень логов | `INFO` по умолчанию |

Ключи **никогда** не кладут в YAML, промпты, HTML или КП.

## `config/llm/`

### `providers.yaml`

Реестр: `base_url`, `default_model`, `api_key_env`, словарь ролей моделей.

Для Qwen:

- **flash** → `qwen-flash` — smoke и (позже) ассистент
- **plus** → `qwen-plus` — тяжёлый разбор ТЗ/КП (S2+)

Эндпоинт в S0: `https://dashscope-intl.aliyuncs.com/compatible-mode/v1`
(регион intl; Beijing `dashscope.aliyuncs.com` с этой машины/прокси не открывался).
При смене региона правьте только `config/llm/providers.yaml`.

### Task YAML

Пример `smoke_chat.yaml`: provider, model, temperature, retries, файл промпта в `src/llm/prompts/`.

Модель выбирается **только** конфигом задачи, не хардкодом в коде маршрутов.

## `config/pricing/` и `config/analogs/`

Появятся на этапах оценки; в S0 могут отсутствовать.

## Битрикс24 и аналитика

Отложено относительно S0 landing. Когда появится:

| Что | Куда |
|-----|------|
| CRM-форма | ссылка/embed на лендинге; **не** входящий вебхук во фронт |
| Метрика | счётчик (в портфолио встречался `113766208` — подтвердить); маскировка полей чата |
| Исходящее событие лида | секрет на бэкенде |

## Лимиты демо

Счётчики в памяти процесса; после рестарта сбрасываются (ожидаемо для MVP).
