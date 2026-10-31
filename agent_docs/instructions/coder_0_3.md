# Coder instructions — Stage 0.3 (S0.3a, local part)

**Role:** @Coder
**Plan:** `agent_docs/plans/stage_0_3.md`
**Contracts:** `lead_form.md` (REFINED in S0.3 — § Fixed in S0.3 is binding), `http_api.md` (CORS by mode), `content.md`
**Rules:** `pd-boundary.mdc`, `landing-site.mdc`, `paths-access.mdc`, `tooling.mdc`, `backend-coding.mdc`, `backend-linting.mdc`, `documentation.mdc`, `command-execution.mdc`

**Run Mode:** default allowlist + sandbox is enough. No installs, no network. The real-mail test is run by the **owner**, not by you.

**Hard rules for this stage**
- Never open, print, copy or create any `.env` file (root or `deploy/sweb/`). Only edit `.env.example` files.
- `deploy/sweb/` code is **stdlib only** and never imports `src/` or `dev/`.
- No PD in logs, test names, fixtures beyond fake values, or commit-able files.
- No new dependencies. `pyproject.toml` changes are tool sections only.

---

## Acceptance criteria

1. Backend env/config split (D-028) done; `APP_ENV=dev` behaves as before; `APP_ENV=prod` without `site_origin` fails at startup.
2. `deploy/sweb/lead_handler/` implements `lead_form.md` fully (all error codes, spool/retry/expiry/cap, IP-hash limit, metadata log).
3. Landing: header button «Оставить заявку» on every page + widget button → `lead.html`; `lead.html` form; `thanks.html`; `js/lead_form.js`.
4. `python -m lead_handler serve` lets you submit the form locally end-to-end (SMTP may fail → spooled → success page).
5. `scripts/dev/check.sh` green, covering `deploy/sweb/`; marker `live_mail` registered and deselected everywhere by default (the tests themselves are written by @Tester).
6. `site_check` enforces lead-form rules and scans `deploy/sweb/` tracked files for secrets.
7. `scripts/deploy/build_sweb_bundle.sh` produces the zip; `probe.cgi` exists.
8. Manuals updated (§ Docs).

---

## 1. Backend env/config split (D-028)

- New `config/app.yaml`:
  ```yaml
  dev:  {log_level: INFO, chat_limit_per_day: 20, estimate_limit_per_day: 1, cors_origins: ["*"], site_origin: ""}
  prod: {log_level: INFO, chat_limit_per_day: 20, estimate_limit_per_day: 1, cors_origins: [],    site_origin: ""}
  ```
  (block style YAML; owner fills `site_origin` for prod later).
- `src/core/settings.py`: add `app_env` (`APP_ENV`, `dev`|`prod`, default `dev`, reject others). Remove `bitrix_*`, `cors_origins`, `chat_limit_per_day`, `estimate_limit_per_day`, `log_level` env fields. Add a typed loader for the active profile of `config/app.yaml` (reuse `core.yaml_load`). In prod: empty `site_origin` → raise with a clear message; effective CORS = `[site_origin]`.
- `src/api/main.py`: log level + CORS from the profile. dev → `allow_origins=["*"]`, `allow_credentials=False`.
- Existing tests (`test_settings_yaml.py`, `test_health.py`) must stay green without edits. Do **not** edit `tests/` (`backend-coding.mdc`); new tests are @Tester's (`tester_0_3.md`).
- Root `.env.example` already matches; do not touch real `.env`.

## 2. Lead handler package `deploy/sweb/lead_handler/`

Suggested modules (adjust names if cleaner, keep responsibilities): `config.py` (JSON profiles + `LEAD_<KEY>` overrides with type coercion from defaults), `envfile.py` (parse `KEY=VALUE`; file path = `LEAD_ENV_FILE` if set, else `<app_dir>/.env`; process env wins), `ids.py`, `validate.py` (fields, phone normalization), `antispam.py` (honeypot, `form_ts` window, Origin), `ratelimit.py` (daily salt + counters, `fcntl.flock` lock), `spool.py`, `mailer.py` (`smtplib.SMTP_SSL` + `ssl.create_default_context()`, timeout), `log.py` (JSON lines, metadata only), `app.py` (WSGI), `__main__.py` (CLI).

- **App dir** = parent of the package directory (`deploy/sweb/` locally, `lead_app/` on hosting). `state_dir` in config is relative to it.
- `deploy/sweb/lead_config.json`: both profiles with every key from `lead_form.md` § Fixed in S0.3, plus `max_body_bytes` (16384). dev: `allowed_origins` `["http://127.0.0.1:5500","http://localhost:5500"]`, `require_https` false. prod: `site_origin` `"https://agents-lab.ru.swtest.ru"` (owner changes to the real domain later), `require_https` true. Defaults: limit 3, min fill 3 s, max age 24 h, retention 14 d, cap 100, flush batch 5, timeout 10 s, state dir `state`.
- **Request flow** (`POST /lead`; other methods → 405 JSON): bounded spool flush → body size cap → Origin/Referer + HTTPS per profile (`forbidden`) → parse urlencoded → honeypot / time window (silent `ok`, log `spam`, not counted) → consent → field validation (`invalid` + field names) → required env present (else `unavailable`) → limit (`limit`) → assign lead ID → send; on SMTP error spool (cap → `unavailable`) → respond.
- **Response:** `Accept` contains `application/json` → JSON per contract; else `303 Location: /thanks.html` on success, small Russian HTML error page with a link to `/lead.html` on reject.
- **IP:** `REMOTE_ADDR` only, hashed with the daily salt; raw IP never written. Previous days' salt/counter files deleted.
- **Spool:** `<state>/spool/<lead_id>.json`, file 0600 (`os.open` with mode), dir 0700; delete after send; expire after `spool_retention_days` (log `expired`).
- **Email:** From `LEAD_SMTP_USER`, To `LEAD_MAIL_TO`, Subject `Заявка #<id> с сайта`, plain UTF-8 body with Russian labels for present fields + received time; `Reply-To` = client email if given.
- **CLI:**
  - `serve` — wsgiref on `127.0.0.1:5500`, serves `<repo>/ai_landing/` static files (no path traversal) + `POST /lead`; refuses to start when `APP_ENV=prod`.
  - `flush` — retry spool (for cron).
  - `selftest [--send]` — prints which required keys are **present** (names only), config profile, state dir writable; `--send` mails «Проверка доставки #<id>» with no PD.
- **CGI entry** `deploy/sweb/public_html/lead.cgi`: shebang placeholder `#!/usr/bin/python3.11` (the bundle script can replace it), LF endings, adds `Path(__file__).resolve().parent.parent / "lead_app"` to `sys.path`, runs the WSGI app via `wsgiref.handlers.CGIHandler`.
- **`.htaccess`** `deploy/sweb/public_html/.htaccess`: `Options +ExecCGI -Indexes`, `AddHandler cgi-script .cgi`, rewrite `^lead$ → lead.cgi`, deny dotfiles and `*.py|*.json|*.log|*.ini` — Apache **2.2** syntax (`Order`/`Deny`) with a `<IfModule mod_authz_core.c>` 2.4 branch.
- **Probe** `deploy/sweb/probe/probe.cgi` (text/plain): Python version + executable, script dir, whether `../lead_app` exists, `HTTPS` flag, TCP connect to `smtp.yandex.ru` 465 and 587 (5 s timeout, result class only). No env dump, no secrets, no file reads outside its own dir.

## 3. Landing + content

- Header on every page (`index`, `about`, `faq`, `policy`, `consent`, `cases/*`, new pages): button «Оставить заявку» → `lead.html` (`../lead.html` from `cases/`), class e.g. `btn btn--primary site-header__cta`.
- Widget: add «Оставить заявку» → `lead.html` next to Telegram/Email; update `content/site/widget.md` warning («для заявки — кнопка „Оставить заявку“»).
- `ai_landing/lead.html`: `<form method="post" action="/lead">`; fields `phone` (required), `email`, `telegram`, `max`, `name`, `message` (maxlength from config defaults), `consent` checkbox (required, **not** checked) with links to `policy.html` / `consent.html`; honeypot `website` (visually hidden, `tabindex="-1"`, `autocomplete="off"`); hidden `form_ts`. All inputs get Metrica masking class `ym-disable-keys`. No file inputs.
- `ai_landing/thanks.html`; `ai_landing/js/lead_form.js` (sets `form_ts`, fetch with `Accept: application/json`, shows `lead_id` on success, maps error codes to texts, shows owner contacts on `unavailable`). CSS via classes in `components.css` (+ `pages/lead.css` if needed); no inline `style=`.
- `content/site/lead_form.md`: labels, hints («телефон обязателен; почта, Telegram, MAX — по желанию», message hint «без конфиденциальных данных»), consent text, thanks text, error texts per code, fallback contacts. HTML copies this text.
- `content/site/policy_placeholder.md`, `consent_placeholder.md` + their HTML pages: still marked draft, but name the flow: form → хостинг в РФ → Яндекс Почта; при сбое хранение до 14 дней; IP только в виде хеша.
- `sitemap.xml`: add `lead.html` (not `thanks.html`).

## 4. Gates

- `pyproject.toml`: pytest `pythonpath = ["src", "deploy/sweb"]`, add marker `live_mail: sends a real email (owner only)`, `addopts = "-m 'not live and not live_mail'"`; mypy `mypy_path` includes `deploy/sweb`, `packages` adds `lead_handler`; ruff `src` adds `deploy/sweb`.
- `scripts/dev/test.sh`, `check.sh`: marker expression `not live and not live_mail`; ruff/mypy/bandit include `deploy/sweb/` (as in `tooling.mdc`). `lint.sh`, `typecheck.sh` likewise. `test_live.sh` stays `-m live`.
- `dev/site_check`: required files `lead.html`, `thanks.html`, `js/lead_form.js`; every page with `site-header` links to `lead.html`; `lead.html` form checks (method/action `/lead` or `/lead.cgi`, all field names, `phone` required, consent without `checked`, honeypot + `form_ts` present, no `type="file"`, masking class on inputs); secret scan over tracked files in `deploy/sweb/` **skipping any file named `.env`** and the `state/` dir (never open them) — flag non-empty `LEAD_SMTP_PASSWORD=` and generic key patterns.

## 5. Bundle script `scripts/deploy/build_sweb_bundle.sh`

Flags: `--noindex`, `--probe`, `--python /path/to/python3.x` (shebang for `lead.cgi` / `probe.cgi`, default `/usr/bin/python3.11`). Output `data/tmp/sweb_bundle/public_html/` (= `ai_landing/*` + `lead.cgi` + `.htaccess` [+ `probe.cgi`]) and `data/tmp/sweb_bundle/lead_app/` (= `lead_handler/` without `__pycache__`, `lead_config.json`, `.env.example` renamed `env.example.txt`), then `data/tmp/sweb_bundle.zip` via `python -m zipfile`. Never copies any `.env` or `state/`. Starts by wiping only `data/tmp/sweb_bundle*` via `mv` to `.trash/` (no `rm`). Prints next steps (point to `manuals/deploy.md`).

## 6. Docs

- `manuals/deploy.md` — rewrite the landing part for sweb: what to build, upload zip in the file manager into `/home/s/scaredmai2/agents-lab_ru/`, extract, `chmod 755 public_html/lead.cgi`, create `lead_app/.env` (0600) from `env.example.txt`, enable HTTPS (requisites), probe procedure + decision branch, cron line `cd <site>/lead_app && /usr/bin/python3.11 -m lead_handler flush`, how to update the site later, troubleshooting (500 from CGI → shebang/permissions/LF; 403 → `.htaccess`). Remove GitVerse Pages / Bitrix mentions. EU backend section stays a stub for S3.
- `manuals/configuration_guide.md` — two env files (names only), `config/app.yaml`, `deploy/sweb/lead_config.json` keys and when to change them; remove Bitrix rows.
- `manuals/quickstart.md` — local form run: create `deploy/sweb/.env` from the example (owner), `cd deploy/sweb && uv run --locked python -m lead_handler serve`, open `http://127.0.0.1:5500/lead.html`.
- `manuals/manual_testing.md` — new section «S0.3 — хостинг и заявки»: probe results table (HTTPS, Python version/path, 465, 587, cron, rewrite) + HITL list from `tester_0_3.md`; drop the Bitrix line from S0.
- `manuals/architecture.md` — tree: `deploy/sweb/` (lead handler), `scripts/deploy/`, `config/app.yaml`; lead flow paragraph (no PD on EU).

## 7. Handoff

Run `scripts/dev/check.sh` (green with the existing tests). Smoke the handler yourself without tests: `serve` + submit the form in a browser or `curl` with fake data and a fake env file via `LEAD_ENV_FILE` (e.g. `.cache/lead_fake.conf` with fake values — never a file named `.env`; SMTP host pointed at a closed local port → expect `spooled`). Keep the handler testable: pure functions for validation/phone/ids, injectable clock, state dir and SMTP sender. Then append to `agent_docs/progress/stage_0_3.md`: `READY_FOR_TEST` + short summary, gate result, anything the owner must do. Blockers → `agent_docs/reports/BLOCKED.md`.
