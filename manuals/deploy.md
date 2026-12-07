# Развёртывание

Продакшен состоит из двух независимых частей:

- **Лендинг + форма заявки** — статический сайт и маленький обработчик формы на Python (только стандартная библиотека) на RU-хостинге **sweb.ru** (бесплатный тариф). Заявка уходит письмом на Яндекс Почту владельца. Персональные данные остаются в РФ.
- **Бэкенд ассистента (EU)** — Docker: чат этого репозитория, отдельный mock/КП и **один Caddy из этого репозитория** на VPS. Публичный хост API: `api.agents-lab.ru`. Тот же Caddy отдаёт демку каталога на голом IP.

Локальный запуск — в [quickstart.md](quickstart.md). Имена переменных и ключи конфига — в [configuration_guide.md](configuration_guide.md). Чеклист приёмки на хостинге — в [manual_testing.md](manual_testing.md) § S0.3.

---

## RU-хостинг sweb.ru: лендинг и форма заявки

### Что где лежит на хостинге

Git на хостинге нет — всё загружается архивом через **файловый менеджер** панели sweb.

```
/home/s/scaredmai2/agents-lab_ru/        ← папка сайта (домены agents-lab.ru, agents-lab.ru.swtest.ru)
├── public_html/                         ← видно из интернета
│   ├── index.html, lead.html, estimate.html, thanks.html, about.html, faq.html, policy.html, consent.html
│   ├── cases/  css/  js/  assets/  robots.txt  sitemap.xml
│   ├── lead.cgi                         ← вход обработчика формы (права 755)
│   └── .htaccess                        ← /lead → lead.cgi, запрет служебных файлов
└── lead_app/                            ← НЕ видно из интернета (рядом с public_html, не внутри!)
    ├── lead_handler/                    ← код обработчика
    ├── lead_config.json                 ← настройки (лимиты, срок хранения, домен сайта)
    ├── env.example.txt                  ← шаблон для .env
    ├── .env                             ← создаёте вы: пароль почты (права 600)
    └── state/                           ← создаётся сам: очередь неотправленных заявок, счётчики, журнал
```

Как работает форма: браузер отправляет `POST /lead` на тот же домен → `.htaccess` передаёт запрос в `lead.cgi` → `lead.cgi` берёт код из `../lead_app` → письмо «Заявка #ID с сайта» уходит с `vladimirpyatnitskij@yandex.ru` на `vpyatnitsky@yandex.ru`. Если почта недоступна, заявка сохраняется в `lead_app/state/spool/` и отправляется позже (до 14 дней).

### Что понадобится

- Компьютер разработчика с этим репозиторием и `uv` (сборка архива — одна команда).
- Доступ к панели sweb, сайт `agents-lab_ru` уже создан.
- **Пароль приложения Яндекса** для `vladimirpyatnitskij@yandex.ru`: Яндекс ID → «Безопасность» → «Пароли приложений» → тип «Почта». Обычный пароль от аккаунта не подойдёт. Новый пароль иногда начинает работать только через 2–3 часа.
- В Яндекс Почте отправителя: «Все настройки» → «Почтовые программы» → разрешить доступ по IMAP с авторизацией «Пароли приложений и OAuth-токены» (без этого Яндекс может отклонять вход по SMTP).

Названия пунктов в панели sweb и в Яндексе могут слегка отличаться — ищите по смыслу.

---

### Шаг 1. Включить HTTPS (один раз)

Форма в боевом режиме принимает заявки **только по HTTPS**.

1. Панель sweb → раздел «SSL-сертификаты» (или «Домены» → SSL).
2. Выберите бесплатный сертификат **Let's Encrypt**. На пробе — для `agents-lab.ru.swtest.ru`. На боевом домене сертификат должен покрывать **оба** адреса, с которых открывают сайт: `agents-lab.ru` и `www.agents-lab.ru`.
3. Если панель требует **реквизиты владельца** (ФИО, паспортные данные и т.п. в профиле аккаунта) — заполните их в профиле и вернитесь к выпуску сертификата. Без реквизитов бесплатный сертификат на бесплатном тарифе может быть недоступен.
4. Если есть опция «Перенаправлять HTTP на HTTPS» — включите.
5. Проверка: `https://agents-lab.ru.swtest.ru/` открывается без предупреждения браузера.

Если HTTPS включить не удаётся — это причина переезда на RU VPS (см. шаг 2, развилка).

### Шаг 2. Проба хостинга (один раз, до загрузки сайта)

Проба отвечает на вопросы: есть ли подходящий Python для CGI, работает ли `.htaccess` с переадресацией, выпускает ли хостинг письма наружу (порты 465/587 Яндекса).

1. На компьютере разработчика, в корне репозитория:
   ```bash
   scripts/deploy/build_sweb_bundle.sh --noindex --probe
   ```
   Результат: папка `data/tmp/sweb_bundle/` и архив `data/tmp/sweb_bundle.zip`.
2. Панель sweb → «Файловый менеджер» → откройте `agents-lab_ru/public_html/`.
3. Загрузите **только два файла** из `data/tmp/sweb_bundle/public_html/`: `probe.cgi` и `.htaccess`.
   - Если файловый менеджер прячет файлы с точкой — включите «Показывать скрытые файлы».
   - Если ваш компьютер не даёт выбрать `.htaccess` (скрытый файл) — загрузите весь `sweb_bundle.zip` в `agents-lab_ru/` и распакуйте (шаг 4) — для пробы это тоже подходит.
4. Выставьте права `probe.cgi` = **755** (в файловом менеджере: «Права» / «Атрибуты» / chmod; отметить выполнение для всех).
5. Откройте в браузере:
   - `https://agents-lab.ru.swtest.ru/probe.cgi`
   - `https://agents-lab.ru.swtest.ru/probe` (проверка переадресации `mod_rewrite`).
6. Перенесите результаты в таблицу [manual_testing.md](manual_testing.md) § S0.3 «Проба».
7. **Удалите `probe.cgi`** с хостинга (`.htaccess` оставьте — его перезапишет основная загрузка).

Как читать ответ пробы:

| Строка | Хорошо | Что делать, если плохо |
|--------|--------|------------------------|
| страница вообще открылась | текст `agents-lab probe` | 500 → см. «Типовые проблемы» (shebang/права/`Options`) |
| `python_version`, `python_ok_for_handler` | `yes` (3.11 или новее) | см. ниже «Другой Python» |
| `python_executable` | путь, например `/usr/bin/python3.11` | запишите — понадобится для `--python` |
| `HTTPS` / `REQUEST_SCHEME` / `X-Forwarded-Proto` | хотя бы одно = `on` или `https` при открытии по https | все `-` → в `.env` добавьте `LEAD_REQUIRE_HTTPS=false` (Origin всё равно обязан быть `https://…`) |
| `via_rewrite` для `/probe` | `yes` | `/probe` дал 404 → форма должна слать на `/lead.cgi` (см. «Типовые проблемы») |
| `REMOTE_ADDR class` | `public` | `private`/`loopback` → лимит «3 заявки в сутки» станет общим на всех; сообщите агенту |
| `tcp smtp.yandex.ru:465` и `tls …:465` | `OK` | только 587 = `OK` → в `.env` добавьте `LEAD_SMTP_PORT=587` |
| `tcp smtp.yandex.ru:587` | `OK` (запасной путь) | оба порта не `OK` → переезд на RU VPS |

**Другой Python.** Если `python_version` ниже 3.11: откройте `probe.cgi` во встроенном редакторе файлового менеджера, замените первую строку на другой путь и обновите страницу. Пробуйте по очереди: `#!/usr/bin/python3.12`, `#!/usr/bin/python3.11`, `#!/usr/local/bin/python3.11`, `#!/usr/bin/env python3`. Подходящий путь запомните для `--python`.

**Развилка (решение по хостингу):**

- HTTPS работает **и** есть Python ≥ 3.11 **и** доступен порт 465 или 587 → продолжаем на sweb (шаг 3).
- Хоть одно из трёх не выполняется → бесплатный sweb не подходит. Сообщите агенту (@Planner): он зафиксирует блокер в `agent_docs/reports/BLOCKED.md` («переезд на RU VPS») и подготовит короткий план для VPS. Дальше этой инструкции не идём.

### Шаг 3. Собрать боевой архив

1. Проверьте домен формы. В `deploy/sweb/lead_config.json`, профиль `prod`, ключ `site_origin` = `https://agents-lab.ru` (без слэша на конце). Обработчик в `prod` принимает заявку только с этого адреса. `www.agents-lab.ru` перенаправляется на него в `public_html/.htaccess`. Если в `lead_app/.env` на хостинге осталась старая строка `LEAD_SITE_ORIGIN=…swtest…` или `LEAD_REQUIRE_HTTPS=false`, удалите или поправьте её: env перекрывает `lead_config.json`. Чат и оценка на EU пускают оба origin (www и apex) — это отдельная настройка, см. раздел EU.
2. Соберите архив (путь Python — из пробы; если он `/usr/bin/python3.11`, флаг можно не указывать). Для боевой выкладки сразу передайте адрес API:
   ```bash
   scripts/deploy/build_sweb_bundle.sh --python /usr/bin/python3.11 \
     --api-base https://api.agents-lab.ru
   ```
   - Без `--noindex` боевой сайт открыт для поиска: `robots.txt` разрешает обход, заголовка `X-Robots-Tag: noindex` нет. Страница `thanks.html` по-прежнему `noindex`. Флаг `--noindex` оставляйте только для пробы на техническом домене.
   - `--api-base https://api.agents-lab.ru` — **обязателен** для боевой выкладки: скрипт записывает этот адрес в `public_html/js/config.js` архива и в `apiBase`, и в `estimateBase` (файл в репозитории не меняется) и печатает итог строкой `Chat API`. Без `--noindex` принимается только `https://`. Без флага остаются локальные адреса из репозитория — на хостинге чат и оценка не работают. DNS и TLS для `api.agents-lab.ru` — в разделе EU ниже.
   - В архив **никогда** не попадают `.env` и `state/` — скрипт это проверяет.
3. Готовый файл: `data/tmp/sweb_bundle.zip` (внутри две папки: `public_html/` и `lead_app/`).

### Шаг 4. Загрузить и распаковать через файловый менеджер

1. Панель sweb → «Файловый менеджер» → откройте папку сайта **`agents-lab_ru/`** — ту, в которой лежит `public_html`, а не саму `public_html`.
2. Если в `public_html/` лежат файлы-заглушки sweb (например, `index.php` или `index.html` от хостинга) — удалите их.
3. Загрузите `sweb_bundle.zip` в `agents-lab_ru/`.
4. Выделите архив → «Распаковать» / «Извлечь» в текущую папку. На вопрос о замене файлов — «Заменить».
5. Проверьте результат:
   - `agents-lab_ru/public_html/lead.html` и `agents-lab_ru/public_html/lead.cgi` существуют;
   - `agents-lab_ru/lead_app/lead_handler/` существует **рядом** с `public_html`, а не внутри неё;
   - если менеджер распаковал всё в лишнюю папку (например, `agents-lab_ru/sweb_bundle/…`) — перенесите `public_html/*` и `lead_app` на свои места.
6. Удалите `sweb_bundle.zip` с хостинга.

**Если в файловом менеджере нет распаковки архивов:**

- Вариант А (проще): FTP/SFTP-клиент, например FileZilla. Данные для входа — в панели sweb, раздел «FTP» (или «Доступы»). Распакуйте архив у себя (или возьмите готовую папку `data/tmp/sweb_bundle/`) и перетащите папки `public_html` и `lead_app` целиком в `agents-lab_ru/`, соглашаясь на замену. Включите в клиенте показ скрытых файлов, чтобы ушёл `.htaccess`.
- Вариант Б (только браузер): создайте папки вручную и загрузите файлы по папкам из `data/tmp/sweb_bundle/`:
   - в `public_html/`: все файлы верхнего уровня (`*.html`, включая `yandex_cd806f8af45ddc4f.html`, `robots.txt`, `sitemap.xml`, `lead.cgi`, `.htaccess`) и папки `css/` (с вложенной `pages/`), `js/`, `cases/`, `assets/`;
  - создайте `lead_app/` рядом с `public_html/`, в неё — `lead_config.json`, `env.example.txt`, `.htaccess` и папку `lead_handler/` со всеми `*.py`.

### Шаг 5. Права доступа

В файловом менеджере («Права» / «Атрибуты» / chmod):

| Путь | Права | Зачем |
|------|-------|-------|
| `public_html/lead.cgi` | **755** | Apache должен запускать скрипт |
| `lead_app/.env` (шаг 6) | **600** | пароль почты читает только ваш пользователь |
| `lead_app/` | 755 или 700 | 700 — надёжнее, если хостинг запускает CGI от вашего пользователя |
| остальные файлы | 644 (обычно уже так) | — |

`lead_app/state/` обработчик создаёт сам с правами 700, файлы в нём — 600.

После **каждой** распаковки проверяйте, что у `lead.cgi` остались права 755.

### Шаг 6. Создать `lead_app/.env` (секреты)

1. В `lead_app/` скопируйте `env.example.txt` в новый файл **`.env`** (или создайте пустой `.env` и вставьте содержимое шаблона).
2. Отредактируйте во встроенном редакторе:
   ```
   APP_ENV=prod
   LEAD_SMTP_USER=vladimirpyatnitskij@yandex.ru
   LEAD_SMTP_PASSWORD=<пароль приложения Яндекса>
   LEAD_MAIL_TO=vpyatnitsky@yandex.ru
   ```
   По результатам пробы при необходимости добавьте строки `LEAD_SMTP_PORT=587` и/или `LEAD_REQUIRE_HTTPS=false`.
3. Сохраните и выставьте права **600**.
4. Никогда не кладите `.env` в `public_html/` и не пересылайте его содержимое.

Если файловый менеджер не даёт создать файл с точкой в начале имени: назовите его `lead.env` и добавьте в конец `public_html/.htaccess` строку
`SetEnv LEAD_ENV_FILE /home/s/scaredmai2/agents-lab_ru/lead_app/lead.env`
(эту строку придётся возвращать после каждого обновления сайта — `.htaccess` перезаписывается архивом).

### Шаг 7. Проверка

1. Откройте `https://agents-lab.ru/lead.html`, введите свой телефон, отметьте согласие, отправьте.
2. Ожидается: на странице «Спасибо! Заявка принята. Номер заявки: #…», в течение минуты на `vpyatnitsky@yandex.ru` приходит письмо «Заявка #… с сайта» (проверьте и «Спам»).
3. Пройдите чеклист [manual_testing.md](manual_testing.md) § S0.3 «Хостинг»: служебные пути (`/lead_app/…`, `/.htaccess`, `/.env`) отдают 403/404, без JavaScript форма тоже работает, четвёртая заявка за день с одного адреса упирается в лимит.
4. Если в тарифе есть SSH: `cd ~/agents-lab_ru/lead_app && /usr/bin/python3.11 -m lead_handler selftest --send` — покажет, какие ключи заданы (только имена), и отправит письмо «Проверка доставки #…» без персональных данных. На бесплатном тарифе SSH обычно нет — тогда достаточно пункта 1.

### Шаг 8. Повторная отправка по расписанию (cron)

Если почта была недоступна, заявки ждут в `lead_app/state/spool/`. Без cron они досылаются при следующей отправке формы (до 5 штук за раз). С cron — регулярно.

Панель sweb → «Планировщик задач» / «Cron» → новая задача, раз в 10–15 минут:

```
cd /home/s/scaredmai2/agents-lab_ru/lead_app && /usr/bin/python3.11 -m lead_handler flush
```

(путь Python — тот же, что в пробе). Команда ничего не печатает, если досылать нечего. Если cron в тарифе нет — отметьте в чеклисте «повтор при следующей заявке».

### Как обновлять сайт потом

1. Внесите изменения в репозиторий (`content/` → `ai_landing/`), прогоните `scripts/dev/check.sh`.
2. Соберите архив тем же способом (шаг 3) и загрузите/распакуйте с заменой (шаг 4).
3. `lead_app/.env` и `lead_app/state/` в архиве отсутствуют — ваши секреты и очередь заявок **не затираются**.
4. Проверьте права `lead.cgi` = 755 (шаг 5). Если использовали `SetEnv` для `lead.env` — верните строку в `.htaccess`.
5. Распаковка не удаляет старые файлы: если страницу убрали из репозитория, удалите её на хостинге вручную.

**Переход на боевой домен** (`agents-lab.ru` / `www.agents-lab.ru`, когда DNS указывает на sweb и выпущен сертификат на оба имени):

1. Форма уже настроена на `https://agents-lab.ru`. `www` перенаправляется туда же. Если на хостинге в `lead_app/.env` остались временные `LEAD_SITE_ORIGIN` / `LEAD_REQUIRE_HTTPS=false` с пробы, уберите их: иначе форма на боевом домене ответит отказом. Чат на EU принимает оба origin.
2. Тексты политики и согласия финальные. После правки этих страниц пересоберите архив и залейте его снова.
3. Собрать архив с `--api-base https://api.agents-lab.ru` и без `--noindex`.

### Где смотреть, что происходит

- `lead_app/state/meta.log` — журнал без персональных данных: время, номер заявки, результат (`sent`, `spooled`, `retry_sent`, `limit`, `forbidden`, `invalid`, `unavailable`, `spam`, `expired`) и класс ошибки почты.
- `lead_app/state/spool/*.json` — неотправленные заявки. **Содержат персональные данные**: не копируйте и не пересылайте; удаляются после отправки или через 14 дней.
- Журнал ошибок Apache — в панели sweb, раздел «Логи» (если есть).

### Типовые проблемы

| Симптом | Причина и что делать |
|---------|----------------------|
| После загрузки `.htaccess` **весь сайт** отдаёт 500 | Хостинг запрещает директиву `Options` в `.htaccess`. Удалите строку `Options +ExecCGI -Indexes -MultiViews` в `public_html/.htaccess`. Если после этого `lead.cgi` перестал запускаться — нужен RU VPS. |
| Форма: «Форма временно недоступна», на `/lead` — 500 | CGI не запускается: (1) права `lead.cgi` не 755; (2) неверный путь Python в первой строке — пересоберите архив с `--python <путь из пробы>`; (3) файл правили в Windows-редакторе и появились окончания строк CRLF — пересоберите и загрузите заново, не правьте `lead.cgi` вручную. |
| 403 на `/lead` или `/lead.cgi` | Запрет из `.htaccess` или CGI не разрешён для папки. Проверьте, что загружен `.htaccess` из архива и строка `AddHandler cgi-script .cgi` на месте. |
| 404 на `/lead` (а `/lead.cgi` отвечает) | Нет `mod_rewrite`. В `ai_landing/lead.html` поменяйте у формы `action="/lead"` на `action="/lead.cgi"` (одна правка, код не меняется), пересоберите и загрузите. Можно попросить агента. |
| Форма: «Форма временно недоступна» (ответ 503) | Смотрите `reason` в `meta.log`: `config_missing` — в `.env` нет ключа (имя в `keys`) или `.env` не читается (права/имя файла); `site_origin_missing` — пустой `site_origin`; `state_unwritable`/`state_error` — нет прав на `lead_app/`; `spool_full` — 100 неотправленных заявок: почта давно недоступна. |
| Форма: «Форму не удалось отправить с этой страницы» (403) | Сначала проверьте, что в `lead_app/.env` стоит `APP_ENV=prod`: в шаблоне `env.example.txt` по умолчанию `dev`, а в режиме dev разрешены только адреса `127.0.0.1` / `localhost`. Затем — что сайт открыт ровно с адреса `site_origin` (другой домен, `http://` вместо `https://`); если хостинг не сообщает скрипту про HTTPS — `LEAD_REQUIRE_HTTPS=false` в `.env`. |
| Форма говорит «Спасибо», а письма нет | Заявка в очереди. В `meta.log` событие `spooled` и `smtp_error`: `SMTPAuthenticationError` — неверный/ещё не активный пароль приложения или не разрешён доступ почтовых программ; `TimeoutError`/`ConnectionRefusedError` — хостинг закрыл порт: попробуйте `LEAD_SMTP_PORT=587`, иначе RU VPS. Проверьте папку «Спам». |
| Всем посетителям сразу «уже отправлено несколько заявок» | Хостинг показывает скрипту адрес прокси вместо адреса посетителя (см. `REMOTE_ADDR class` в пробе). Сообщите агенту. |
| `/lead_app/…` или `.env` открываются в браузере | `lead_app` оказался внутри `public_html`. Перенесите его на уровень выше (рядом с `public_html`) и смените пароль приложения Яндекса. |

---

## Бэкенд ассистента (EU) — DNS, VPS, общий Caddy, compose

Публичный хост API: **`https://api.agents-lab.ru`**. Сайт на sweb уже смотрит на этот адрес. Сейчас на VPS 80/443 держит Caddy из `/root/catalog_agent`, поэтому `api.agents-lab.ru` пока открывает демку каталога. Цель этого раздела: один Caddy **из этого репозитория** принимает 80/443 и разводит каталог, чат и оценку.

Агенты **не** создают DNS и **не** ходят по SSH — шаги ниже выполняет владелец. Чеклист приёмки — [manual_testing.md](manual_testing.md) § S3a.

### Что где будет лежать

```
/root/portfolio_sell/          клон этого репо: chat + Caddy
/root/kp_estimate/             временный mock POST /estimate; позже отдельный проект КП
/root/catalog_agent/           только приложение каталога; его Caddy останавливаем
/root/tz_app/                  старый HTML КП на :8888, пока не трогаем
```

Публичная карта:

| Вход | Куда |
|------|------|
| **80 / 443** | `agentslab-caddy` из `/root/portfolio_sell` |
| `https://api.agents-lab.ru/chat*`, `/health*` | `agentslab-chat:8080` |
| `https://api.agents-lab.ru/estimate*` | `kp-mock:8081` |
| `http://193.228.139.99/` | `catalog_agent-app-1:8080` |
| `http://193.228.139.99:8888/` | старый КП, напрямую, вне Caddy |

Внутри контейнера Caddy адрес `127.0.0.1` — это сам Caddy. Поэтому в боевом `Caddyfile` upstream’ы — имена контейнеров, не loopback хоста.

Секреты чата — `/root/portfolio_sell/.env` (не в git): `APP_ENV=prod` и ключ провайдера из `config/llm/assistant_classify.yaml` / `assistant_answer.yaml`. Сейчас это `OPENAI_API_KEY`. Шаблон имён — `.env.example`. Персональные данные заявок на EU не попадают.

CORS в `prod`: `https://www.agents-lab.ru` и `https://agents-lab.ru`.

Код на сервер: `git clone` / `git pull` с `https://github.com/VladimirPyat/portfolio_sell.git`. Образ чата собирается без лендинга: страницы по-прежнему живут на sweb.

### Чеклист владельца (порядок)

Между остановкой Caddy каталога и стартом нового Caddy каталог на `http://IP/` коротко недоступен. Шаги 6–7 делайте подряд.

#### 0. Что уже должно быть

1. SSH на VPS.
2. Docker и Docker Compose.
3. DNS: `dig +short api.agents-lab.ru` → `193.228.139.99`. Запись уже есть; без неё Caddy не выпустит сертификат.
4. Сеть каталога существует: `docker network ls` содержит `catalog_agent_default`.
5. Снаружи открыты 80 и 443.
6. Исходящий HTTPS с VPS к API OpenAI.

Локальный `:8082` на машине разработчика к VPS не относится. `myapp` на `:8000` к запуску чата не нужен — его можно остановить отдельно.

#### 1. Забрать этот репозиторий

На VPS, если клона ещё нет:

```bash
git clone https://github.com/VladimirPyat/portfolio_sell.git /root/portfolio_sell
```

Если каталог уже есть:

```bash
cd /root/portfolio_sell
git pull
```

Нужны файлы после этой подготовки: `compose.yaml`, `Caddyfile`, `Dockerfile`, `config/`, `src/`, `content/`.

#### 2. Env чата

```bash
cd /root/portfolio_sell
# создайте .env из .env.example
```

Минимум:

```
APP_ENV=prod
OPENAI_API_KEY=…
```

```bash
chmod 600 /root/portfolio_sell/.env
```

Файл не коммитить и не класть в образ. Compose для контейнера chat и так выставляет `APP_ENV=prod`.

#### 3. Поднять чат без Caddy

Caddy каталога пока держит 80/443, поэтому сначала только chat:

```bash
cd /root/portfolio_sell
docker compose up -d --build chat
curl -s http://127.0.0.1:8080/health
# → {"status":"ok"}
```

Сервис `mock` из этого compose на VPS **не** запускайте. Оценка живёт в `/root/kp_estimate`.

Если `kb_loaded` в `docker compose logs chat` нет или контейнер сразу выходит — смотрите логи: чаще всего нет ключа или `.env` не читается.

#### 4. Поднять временный mock в отдельной папке

```bash
mkdir -p /root/kp_estimate
cp /root/portfolio_sell/scripts/mock_estimate/server.py /root/kp_estimate/server.py
docker stop kp-mock 2>/dev/null || true
docker rm kp-mock 2>/dev/null || true
docker run -d --name kp-mock --restart unless-stopped \
  --network agentslab_default \
  -e MOCK_ESTIMATE_HOST=0.0.0.0 \
  -e MOCK_ESTIMATE_PORT=8081 \
  -v /root/kp_estimate/server.py:/server.py:ro \
  python:3.11-slim-bookworm \
  python3 /server.py
```

Сеть `agentslab_default` появляется после первого `docker compose up` чата. Порт 8081 наружу не публикуйте.

Проверка из сети чата:

```bash
docker run --rm --network agentslab_default python:3.11-slim-bookworm \
  python3 -c "import urllib.request; print(urllib.request.urlopen(urllib.request.Request('http://kp-mock:8081/estimate', data=b'{\"mode\":\"mock\"}', headers={'Content-Type':'application/json'})).read().decode())"
```

Ожидается JSON с `mode=mock`. Позже эту папку заменит отдельный проект КП; путь `/estimate*` в Caddy останется тем же.

#### 5. Убрать Caddy из compose каталога, приложение оставить

Снять только `ports` недостаточно: сервис `caddy` всё равно будет запускаться. В каталоге оставляем одно приложение. Общий вход дальше держит Caddy этого репозитория.

Удобный порядок: поправить `compose.yaml` локально в репозитории каталога, отправить на GitHub, на сервере сделать `git pull`. Через nano на VPS тот же файл тоже можно заменить целиком.

Целевой `/root/catalog_agent/compose.yaml`:

```yaml
# Catalog demo app only. Public 80/443 belong to Caddy in /root/portfolio_sell.
# Secrets stay in .env next to this file (never in git or the image).
services:
  app:
    build: .
    env_file: .env
    environment:
      WEB_CONFIG_PATH: config/web.prod.yaml
      # No colon on purpose: unset -> openai is probed; explicit empty value in .env -> probe skipped.
      LLM_PREFER_PROVIDER: ${LLM_PREFER_PROVIDER-openai}
    volumes:
      - traces:/app/data/traces
    expose:
      - "8080"
    restart: unless-stopped
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"

volumes:
  traces:
```

Сервис `caddy` и тома `caddy_data` / `caddy_config` из compose убираем. `Caddyfile` каталога можно оставить на диске: рабочим входом он больше не будет. `.env` каталога не трогаем.

На сервере после `git pull` (или после замены файла):

```bash
cd /root/catalog_agent
docker compose stop caddy
docker compose up -d --remove-orphans
docker ps --format 'table {{.Names}}\t{{.Ports}}\t{{.Status}}'
```

`--remove-orphans` удаляет старый контейнер `catalog_agent-caddy-1`, которого больше нет в compose. Приложение не пересобирайте без нужды: `up -d` достаточно.

Ожидание:

- `catalog_agent-caddy-1` в `docker ps` нет;
- `catalog_agent-app-1` работает, по-прежнему только внутренний `8080/tcp`;
- `ss -tlnp | grep -E ':80|:443'` больше не показывает docker-proxy каталога.

`catalog_agent-app-1` остаётся в сети `catalog_agent_default`. Caddy этого репо подключается к той же сети и ходит в каталог по имени контейнера.

Старый КП на `:8888` не останавливайте.

#### 6. Поднять Caddy этого репозитория

Сразу после освобождения 80/443:

```bash
cd /root/portfolio_sell
docker compose --profile vps up -d --build chat caddy
docker compose --profile vps ps
```

Caddy сам запросит Let’s Encrypt для `api.agents-lab.ru`. Каталог на голом IP остаётся по HTTP, как сейчас (`SITE_ADDRESS` у каталога пустой).

Перечитать конфиг без пересоздания контейнера:

```bash
cd /root/portfolio_sell
docker compose --profile vps exec caddy caddy reload --config /etc/caddy/Caddyfile
```

#### 7. Проверка TLS и маршрутов

1. С VPS и снаружи:
   ```bash
   curl -sI http://193.228.139.99/ | head
   curl -s https://api.agents-lab.ru/health
   ```
   Каталог снова открывается на IP. `/health` → `{"status":"ok"}`, сертификат без предупреждения.
2. С машины разработчика:
   ```bash
   curl -s -X POST https://api.agents-lab.ru/estimate \
     -H 'Content-Type: application/json' -H 'Origin: https://www.agents-lab.ru' \
     -d '{"mode":"mock"}'
   curl -s -X POST https://api.agents-lab.ru/chat \
     -H 'Content-Type: application/json' -H 'Origin: https://agents-lab.ru' \
     -d '{"message":"Сколько стоит помощник для сайта?"}'
   ```
   Оценка: успешный mock → `mode=mock`; повтор в те же сутки → `limit`.
3. `http://193.228.139.99:8888/` по-прежнему открывает старый КП.
4. Чат с сайта: виджет на apex должен отвечать. Логи: `docker compose logs chat` — только метаданные.

Лендинг уже собран с `--api-base https://api.agents-lab.ru`. Повторно заливать sweb для запуска API не нужно, пока не менялись страницы.

#### 8. Если лимиты чата срабатывают сразу у всех

Caddy приходит в chat с адреса Docker-сети, не с `127.0.0.1`. В `config/app.yaml` prod уже разрешён диапазон `172.16.0.0/12`. Если лимит всё равно общий:

```bash
docker inspect agentslab-caddy --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}'
```

Добавьте этот адрес в `ip.trusted_proxies`, закоммитьте, на сервере `git pull` и `docker compose --profile vps up -d --build chat`.

### Как обновлять потом

| Что изменили | Действие на VPS |
|--------------|-----------------|
| `content/` (база чата) | `cd /root/portfolio_sell && git pull && docker compose --profile vps up -d --build chat` |
| Страницы лендинга | пересобрать архив и залить на sweb; Caddy страницы не отдаёт |
| `Caddyfile` или новая демка | `git pull`, затем `caddy reload` как в шаге 6 |
| mock → отдельный КП | заменить процесс в `/root/kp_estimate`, имя контейнера лучше оставить `kp-mock` |

`.env` при `git pull` не затирается.

### Типовые проблемы (EU)

| Симптом | Что сделать |
|---------|-------------|
| Caddy не выдаёт сертификат | DNS A `api` не на `193.228.139.99`; либо 80/443 ещё держит Caddy каталога |
| `compose` не стартует Caddy: сеть `catalog_agent_default` не найдена | каталог не запущен или сеть называется иначе: `docker network ls` |
| `/estimate` → 502, `/health` ок | нет контейнера `kp-mock` или он не в сети `agentslab_default` |
| `http://IP/` не открывает каталог | `catalog_agent-app-1` остановлен или Caddy не в сети `catalog_agent_default` |
| Порт 80/443 занят | в compose каталога снова есть сервис `caddy` с портами; уберите сервис, `git pull`, `docker compose up -d --remove-orphans` |
| CORS в браузере с сайта | Origin должен быть www или apex |
| Чат на VPS: `llm_config` / 500 | в `.env` нет `OPENAI_API_KEY` или файл не 600 |
| Лимиты чата «сразу исчерпаны» у всех | адрес Caddy не попал в `ip.trusted_proxies` — шаг 8 |
| `/estimate` → 429 `limit` | норма при лимите mock 1/сутки |
| `api.agents-lab.ru` открывает каталог | работает ещё старый Caddy каталога, новый блок не активен |
| `api.agents-lab.ru` открывает сайт sweb | A-запись `api` указывает не на этот VPS |

## Индекс аналогов

`docs/output.csv` и собранный индекс не публикуются. Для MVP chat/mock на VPS индекс аналогов не обязателен (HTTP estimate — mock без lookup). Когда появится боевой KP-сервис — копирование индекса опишем отдельно.
