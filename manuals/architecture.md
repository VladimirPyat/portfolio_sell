# Архитектура

Краткое описание **реализованной** системы для людей. Проектный замысел агентов — в `agent_docs/plans/` (сюда не копируем).

## Назначение

Маркетинговый лендинг + (позже) ассистент и оценщик ТЗ. Сейчас: каркас EU-бэкенда (`core`, `llm`, `guard`, `GET /health`), статический сайт с двумя кейсами и **форма заявки** с обработчиком на RU-хостинге (письмо владельцу на Яндекс Почту). Чат не собирает контакты.

## Структура проекта

```
src/
  core/              # settings: режим APP_ENV + профиль config/app.yaml, YAML load, logging
  llm/               # OpenAI-совместимый клиент, реестр, prompts/
  guard/             # редакция ПД
  api/               # FastAPI: пока только GET /health; CORS по режиму
config/
  app.yaml           # профили dev/prod EU-бэкенда: лимиты, log_level, site_origin
  llm/               # providers.yaml + task YAML (smoke_chat → qwen-flash)
content/
  cases/             # SSOT кейсов (order-scout, site-assistant)
  faq/               # FAQ
  site/              # контакты, виджет, форма заявки, черновики policy/consent
ai_landing/
  css/
    base.css         # токены / reset
    layout.css       # оболочка страницы
    components.css   # кнопки, карточки, виджет, форма заявки
    pages/           # home, case, faq, about, lead
  js/                # widget + pd_redact + lead_form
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
  site_check/        # проверка лендинга (секреты, CDN, inline style, форма заявки) + секреты deploy/sweb
tests/
  unit/ live/ fixtures/
scripts/
  dev/               # env, test, lint, typecheck, check, run
  deploy/            # build_sweb_bundle.sh — архив для загрузки на sweb
data/                # индекс аналогов, eval, traces, tmp (часть в gitignore)
docs/                # спеки; CSV аналогов — конфиденциально
manuals/             # эта документация
agent_docs/          # планы и инструкции агентов
```

## Модули и границы

- **core** — секреты и режим (`APP_ENV`: `dev` / `prod`) из env; параметры режима (лимиты, уровень логов, `site_origin`) из `config/app.yaml`. В `prod` без `site_origin` бэкенд не стартует. Логи без тел сообщений пользователя.
- **llm** — фабрика по имени задачи; провайдер и модель только из `config/llm/`; нет ключа → ошибка при создании клиента.
- **guard** — плейсхолдеры `[TYPE_REDACTED]` (PHONE, EMAIL, TELEGRAM, NUMERIC_ID); те же правила в `ai_landing/js/pd_redact.js`.
- **api** — liveness `GET /health`. CORS: `dev` — открыт (без cookies), `prod` — только `site_origin`. Маршруты chat/estimate — позже. Заявки в этот API **не** входят.
- **lead_handler** (`deploy/sweb/`) — единственный канал персональных данных. Отдельный от `src/` пакет на стандартной библиотеке Python: не импортирует `src/`, работает как CGI на хостинге и как локальный сервер `serve`.
- **content → ai_landing** — факты в markdown; HTML — витрина. При расхождении побеждает `content/`.

## Потоки данных

**Страницы.** Браузер открывает статику на RU-хостинге. Виджет хранит **уже отредактированную** историю в `sessionStorage`; живой чат с EU-бэкендом — S1.

**Заявка.** Кнопка «Оставить заявку» (шапка каждой страницы и виджет) → `lead.html` → `POST /lead` на тот же домен → `.htaccess` → `lead.cgi` → `lead_handler`:

1. проверка Origin (только адрес сайта, только HTTPS в `prod`), honeypot и времени заполнения (боты получают «успех» без отправки);
2. согласие и поля (телефон обязателен, нормализуется в `+7…`; email / Telegram / MAX / имя / сообщение — по желанию);
3. дневной лимит по хешу IP с солью дня (сам IP не сохраняется);
4. письмо «Заявка #ID с сайта» через SMTP Яндекса владельцу; при сбое — файл в очереди `state/spool/` (600), повтор при следующих заявках или по cron, удаление через 14 дней;
5. ответ: JSON для JS (`lead_id`) или переход на `thanks.html` без JS.

Журнал `state/meta.log` содержит только метаданные (время, ID, исход, класс ошибки). На EU-бэкенд персональные данные не попадают.

## Открытые вопросы реализации

HITL: финальные policy/consent/FAQ; результаты пробы sweb (HTTPS, Python, порты SMTP, cron, `mod_rewrite`) и решение sweb / RU VPS; счётчик Метрики (при финальном деплое); опционально домен для демо Case B; опционально операционные цифры для Case A.
