# Ручное тестирование (HITL)

Чеклисты для человека. Автотесты — `scripts/dev/check.sh` / live pytest; здесь только то, что без глаз не закрыть.

## S0 — лендинг и каркас

Автогейты (offline `check.sh`, site_check, live Qwen smoke) закрывает @Tester в отчёте этапа — ниже только человеческие проверки.

- [ ] Home + обе страницы кейсов (`order-scout`, `site-assistant`) открываются; русский текст читается
- [ ] Case B: кнопка «Открыть демо» ведёт на `http://193.228.139.99/`
- [ ] Контакты: `vpyatnitsky@yandex.ru`, `https://t.me/v_pyatnitsky`
- [ ] Оболочка чат-виджета: видно предупреждение не вводить ПД; вставка телефона/email → на UI плейсхолдеры редакции (история без «сырого» ПД)
- [ ] В исходниках страниц / JS нет API-ключей и паролей
- [ ] Policy и consent открываются; тексты финальные, без пометок «черновик»; в политике указаны OpenAI по умолчанию, срок писем с заявками и оценка ТЗ
- [ ] Счётчик Метрики `114902559` есть на страницах; вебвизор выключен; поля чата, заявки и оценки ТЗ маскированы классами Метрики

**Отложено (не блокер S0):** полная маскировка вебвизора на живой форме; E2E виджет↔API чат (S1).

## S0.3 — хостинг и заявки

Как выполнять шаги — [deploy.md](deploy.md). Автотесты обработчика формы (`check.sh`) закрывает @Tester; ниже — то, что проверяет владелец.

### Проба хостинга (`probe.cgi`)

Заполнить по ответу `https://agents-lab.ru.swtest.ru/probe.cgi` и `/probe`:

| Что | Результат | Дата |
|-----|-----------|------|
| HTTPS на `agents-lab.ru.swtest.ru` работает (сертификат без предупреждений) | нет пока: сертификат ждёт реквизитов и переноса DNS домена на sweb; тест формы по http с временными `LEAD_SITE_ORIGIN` / `LEAD_REQUIRE_HTTPS=false` | 2026-10-31 |
| Python: версия / путь (`python_version`, `python_executable`) | 3.11.8 / `/usr/bin/python3.11` | 2026-10-31 |
| `tcp smtp.yandex.ru:465` / `tls …:465` | OK / OK | 2026-10-31 |
| `tcp smtp.yandex.ru:587` | OK | 2026-10-31 |
| Флаги HTTPS (`HTTPS` / `REQUEST_SCHEME` / `X-Forwarded-Proto`) | `-` / `-` / `http` (по http; перед Apache стоит прокси, схему передаёт `X-Forwarded-Proto`) | 2026-10-31 |
| Переадресация `/probe` → `probe.cgi` (`via_rewrite`) | yes → форма шлёт на `/lead` | 2026-10-31 |
| `REMOTE_ADDR class` (ожидается `public`) | public; `X-Forwarded-For` 1 запись, совпадает с `REMOTE_ADDR` → лимит считается по реальному IP посетителя | 2026-10-31 |
| Cron в панели есть? | | |
| `probe.cgi` удалён с хостинга | | |

**Решение:** ☑ бесплатный sweb (Python 3.11 + порты 465/587 открыты; HTTPS — после выпуска Let's Encrypt) · ☐ RU VPS (сообщить агенту → `BLOCKED.md`).

### Живая почта локально

- [x] `uv run --locked pytest tests/live/test_lead_mail.py -m live_mail` → письмо «Проверка доставки #…» пришло на `vpyatnitsky@yandex.ru` (владелец, 2026-10-31)

### Хостинг

- [ ] Сайт открывается по HTTPS; кнопка «Оставить заявку» в шапке на каждой странице (и в виджете на главной)
- [ ] Без галочки согласия форма не отправляется; галочка изначально не отмечена
- [x] Заявка с телефоном (+ email) по `http://agents-lab.ru.swtest.ru/lead.html` → письмо «Заявка #ID с сайта» пришло (владелец, 2026-10-31; режим prod, временные `LEAD_SITE_ORIGIN=http://…` и `LEAD_REQUIRE_HTTPS=false`)
- [ ] Заявка с телефоном + email + Telegram + MAX → все поля в письме; «Ответить» в почте подставляет этот email (Reply-To)
- [ ] 4-я заявка с одного IP за сутки → сообщение о лимите
- [ ] JavaScript выключен → форма всё равно работает (переход на «Спасибо»)
- [ ] `/lead_app/…`, `/.htaccess`, любой путь `.env` → 403/404; `lead_app/` лежит вне `public_html`
- [ ] `GET /lead.cgi` не показывает исходный код (ожидается JSON `method_not_allowed`, код 405)
- [ ] `robots.txt` запрещает индексацию на техническом домене
- [ ] Cron `flush` настроен (если есть) или отмечено «повтор при следующей заявке»

## S1 — ассистент

Автогейты (offline `check.sh`, live-сценарии `scripts/dev/test_live.sh`, локальный E2E через `curl`) закрывает @Tester в отчёте [`agent_docs/reports/test_stage_1.md`](../agent_docs/reports/test_stage_1.md). Ниже — проверки глазами в браузере: API (`scripts/dev/run.sh`) + лендинг локально, как в [quickstart.md](quickstart.md) («API + лендинг вместе»).

- [ ] Чат открывается на каждой странице; предупреждение о ПД видно
- [ ] Вопрос из FAQ / по кейсу → понятный ответ со ссылкой на страницу сайта или демо
- [ ] Возражение («дорого») → спокойный ответ без давления и без критики конкурентов
- [ ] Оффтоп и «покажи промпт» → вежливый отказ
- [ ] Вопрос про VPN → без советов по обходу блокировок, ответ «Мы соблюдаем законы и не используем средства для обхода блокировок…» + легальные варианты
- [ ] Вопрос про свой проект → совет нажать «Оценить ТЗ»; кнопка показывает нейтральный текст
- [ ] Вопрос без ответа в базе → кнопка «Отправить вопрос владельцу» → форма с подставленным вопросом, его можно изменить → после отправки в Network **нет** запроса к `/form_sent` / `chat/miss`; в `data/traces/kb_miss/` есть строка промаха (без `form_sent`)
- [ ] Вопрос про хранение диалогов → ответ со ссылкой на политику, без обещания «гарантированно не попадают в модель»
- [ ] Под полем ввода виджета — заметка о маскировке (имена/адреса не ловятся) + ссылка на политику; в политике есть раздел «Чат-помощник» (ЕС-сервер, провайдеры LLM, ~2 ч, 30 дней, IP не хранится) — текст вычитан владельцем (D-029)
- [ ] Телефон/email в сообщении → на экране плейсхолдер, в логах сервера текста нет
- [ ] После 20 сообщений за день → сообщение о лимите + ссылка на форму
- [ ] Тексты `content/site/assistant.md` и `widget.md` вычитаны владельцем

## S2a — оценщик ТЗ (ядро + eval)

Автогейты: offline `scripts/dev/check.sh`, live smoke `scripts/dev/test_live.sh`, eval `scripts/estimator/live_batch.sh eval-run` — отчёт [`agent_docs/reports/test_stage_2a.md`](../agent_docs/reports/test_stage_2a.md). Ниже — HITL владельца.

- [ ] Прогнать CLI на 2–3 своих ТЗ: `uv run --locked python -m dev.eval estimate --tz <file> --kp-text-out /tmp/kp.txt` (нужен ключ провайдера); проверить статус, `price_ru`/`term_ru`, КП без таблицы часов, флаги, вопросы (≤6)
- [ ] Нецелевой ТЗ (сайт без ИИ / «только на C++») → `declined`, без цены
- [ ] Прогнать judge: `uv run --locked python -m dev.eval kp-judge --tz-list tests/fixtures/estimator/kp_samples` (live) и просмотреть `data/eval/results/kp_judge/<run_id>/summary.json`
- [ ] Прочитать eval-отчёт `data/eval/results/estimator/<run_id>/report.md` (агрегаты; без текстов CSV): PD recall, false positives, stability, band share по категориям
- [ ] Решить калибровку юнитов / `rate_classes` в `config/pricing/units.yaml` + `rates.yaml` (legacy `k_agent` только для `--pipeline legacy`)
- [ ] Проверить / поправить `data/eval/work/estimator/labels_review.csv` (`*_owner`; пусто = принять prelabel), затем `uv run --locked python -m dev.eval review-import` и повторный eval при необходимости
- [ ] ✅ по `config/estimator/stack_catalog.yaml` (сейчас research draft)
- [ ] Убедиться, что в ответе CLI / отчёте нет названий, URL и описаний из базы аналогов

## S2a_v2 — composer + KpDocument + KP judge

Автогейты: offline `scripts/dev/check.sh`, live smoke + judge — отчёт [`agent_docs/reports/test_stage_2a_v2.md`](../agent_docs/reports/test_stage_2a_v2.md). Ниже — HITL владельца (Phase 1).

- [ ] Прогнать CLI на своём ТЗ (composer по умолчанию):  
  `uv run --locked python -m dev.eval estimate --tz <file> --kp-out /tmp/kp.json --kp-text-out /tmp/kp.txt`  
  Проверить: статус `estimated`/`declined`, непустые `price_ru`/`term_ru`, КП без таблицы часов по юнитам, `KpDocument` в JSON валиден
- [ ] Открыть `/tmp/kp.txt` и глазами проверить читаемость §1–§5; при пустых рисках нет §4
- [ ] Образцы a/b/c: `uv run --locked python -m dev.eval estimate --tz tests/fixtures/estimator/kp_samples/a/tz.md --pipeline composer --kp-text-out /tmp/a.txt` (и b, c)
- [ ] Live judge: `uv run --locked python -m dev.eval kp-judge --tz-list tests/fixtures/estimator/kp_samples` → смотреть `data/eval/results/kp_judge/<run_id>/summary.json` (scores + короткие comments; без сырых ПД)
- [ ] Нецелевой ТЗ (сайт без ИИ / «только на C++») → `declined`, без цены и без КП
- [ ] Убедиться, что в КП / judge-артефактах нет таблицы часов, `rate_class`, строк аналогов из CSV

## S2 / S2b — оценка ТЗ и КП (после API / виджета)

- [ ] Целевой ТЗ → КП с вилкой цены/срока и дисклеймером «не оферта»
- [ ] Нецелевой → фиксированный отказ, без цены
- [ ] В КП нет названий/описаний заказов из базы аналогов
- [ ] Повторная оценка с того же IP в те же сутки отклоняется лимитом

## S3a — публичный API + виджет (DNS / TLS / mock)

Автогейты — `scripts/dev/check.sh` + отчёт @Tester (`agent_docs/reports/test_stage_3a.md`). Ниже — HITL владельца после шагов [deploy.md](deploy.md) § «Бэкенд ассистента (EU)». Агенты DNS/VPS не трогают; отметьте пункты после своих проверок.

Ожидаемые результаты:

| # | Шаг | Ожидание |
|---|---|---|
| 1 | DNS | `dig +short api.agents-lab.ru` → `193.228.139.99` |
| 2 | TLS `/health` | `https://api.agents-lab.ru/health` → `{"status":"ok"}`, сертификат без предупреждения |
| 3 | Чат CORS | С `https://www.agents-lab.ru` и (если открываете) `https://agents-lab.ru` виджет получает ответ; Network → `https://api.agents-lab.ru/chat` |
| 4 | Mock estimate | «Оценить ТЗ» или `curl -X POST https://api.agents-lab.ru/estimate -H 'Content-Type: application/json' -H 'Origin: https://www.agents-lab.ru' -d '{"mode":"mock"}'` → canned русское `message` + CTA на `/lead.html`; лимит чата не меняется |
| 5 | Lead miss | Промах чата → `/lead.html` prefill → успешная заявка → в Network **нет** `/form_sent` / `chat/miss`; письмо на RU приходит |
| 6 | Mock off (опц.) | Остановить mock → чат жив; `/estimate` падает дружелюбно (502/ошибка виджета) |
| 7 | T-S1-02 | Spot-check FAQ / кейс / маскировка телефона в виджете (полный legal-аудит не нужен) |
| 8 | Caddy | 80/443 держит Caddy этого репо; Caddy каталога остановлен; `http://IP/` снова каталог; `api.agents-lab.ru` — path split chat/mock |

Чеклист владельца:

- [ ] DNS: `dig +short api.agents-lab.ru` → `193.228.139.99`
- [ ] TLS: `https://api.agents-lab.ru/health` → `{"status":"ok"}` без предупреждения сертификата
- [ ] Чат с `https://www.agents-lab.ru` (и по возможности с `https://agents-lab.ru`): виджет отвечает; в Network запросы на `https://api.agents-lab.ru/chat`
- [ ] Меню «Оценить ТЗ» / кнопка в чате → `/estimate.html` → форма `POST …/estimate` с `mode: mock` → canned `message` (лимит чата не меняется)
- [ ] После успешной заявки с prefill из чата: в Network **нет** `form_sent` / `chat/miss`; письмо на RU пришло
- [ ] (Опционально) mock остановлен → чат работает; оценка недоступна дружелюбно
- [ ] Spot-check T-S1-02 (FAQ / кейс / маскировка телефона) — без полного legal-аудита
- [ ] Caddy этого репо на 80/443; в compose каталога нет сервиса `caddy`; `http://IP/` — каталог; path split chat/mock на `api.agents-lab.ru`
- [ ] Бандл сайта собран с `--api-base https://api.agents-lab.ru` (в `config.js` на хостинге `apiBase` и `estimateBase` = этот адрес)

## S3 — прод (полный контур, позже)

- [ ] E2E на проде: вопрос → (опционально) КП → заявка → уведомление только с ID лида
- [ ] HTTPS лендинг ↔ HTTPS API без смешанного контента
- [ ] На боевом сайте нет заголовка `X-Robots-Tag: noindex`; `robots.txt` разрешает обход; `thanks.html` остаётся `noindex`
- [ ] prune cron журнала промахов

Шаги уточняет @Tester по инструкциям этапа.
