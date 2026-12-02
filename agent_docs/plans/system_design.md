# System design

Status: DRAFT (Architect overview v1.5 + **Planner S3a refine** 2026-11-29) · Historical Planner notes for S0/S1 remain below; **S2a / S2a_v2 / estimator-rewrite notes are SUPERSEDED for this repo’s MVP** (see `drafts/masterplan_v1_5_delta.md` marked obsolete). Frame → `agent_docs/plans/masterplan.md` v1.5. Contracts: `http_api.md` / `assistant.md` REFINED in S3a.

## Data flow (v1.5 MVP)

```mermaid
flowchart LR
  subgraph Browser
    L[Landing pages] --> W[Chat widget<br/>warning + JS PD filter]
    L --> F[Lead form<br/>consent, honeypot]
    L --> M[Yandex Metrica<br/>inputs masked]
  end
  subgraph RU["RU hosting — www.agents-lab.ru"]
    S[static ai_landing/]
    LF[lead_form]
    SP[(state dir: spool, IP-hash, meta log)]
  end
  subgraph EU["EU — api.agents-lab.ru (Caddy path split)"]
    CH[chat upstream<br/>/chat*]
    MOCK[mock estimate upstream<br/>/estimate* — canned]
  end
  S --> L
  F -- same-origin POST, PD --> LF
  LF -- SMTP --> YM[(Yandex Mail)]
  LF <--> SP
  W -- redacted text, CORS www --> CH
  W -. POST /estimate mode mock .-> MOCK
  CH --> G[guard] --> AS[assistant] --> KB[kb]
  AS --> TR[(kb_miss redacted, 30 d)]
  AS --> LLM[llm]
  C[content/ SSOT] --> L
  C --> KB
  PAR[parser S4] -. external KP later .-> KP[(external KP service)]
```

PD boundary (D-022): contacts only via RU lead form → mailbox/spool. EU never receives contacts. Widget + `guard` redact chat text; no raw pre-guard storage; **D-004 / D-031:** redacted KB-miss questions in `data/traces/kb_miss/` (30 d); **no** `form_sent` EU callback. Browser → EU chat directly for now (D-032); IP = daily-salted hash in memory only. Analog/estimator pipeline is **out of MVP** in this repo (D-030); mock estimate returns canned JSON on a **separate** upstream so chat can stay up when mock is off.

Content sync (D-018): unchanged. Landing may stay hand-uploaded; KB reads `content/`.

Estimator modes (D-020/D-021) and in-repo КП: **deferred** with external KP / reopen — not S3a/S3 exit.

## Modules

### core
- Purpose: settings; YAML loading; logging without user text. D-028: env (root `.env`) carries only secrets (provider keys, Serper key, optional Telegram token) + `APP_ENV=dev|prod`; tunables come from tracked `config/app.yaml` profile `dev`/`prod`: `log_level`, `chat_limit_per_day` (20), `estimate_limit_per_day` (1), `cors` (dev: open — any origin, server bound to 127.0.0.1; prod: only `site_origin`), `site_origin` (prod required, fail fast). S0.3 cleanup: move `CORS_ORIGINS` / `*_LIMIT_PER_DAY` / `LOG_LEVEL` from env fields to the config profile; remove Bitrix fields. `LEAD_*` vars are **not** read by `core` — they belong to `lead_form`.
- Inputs: env (`.env.example` names only), `config/`.
- Outputs: typed settings.
- Success: missing required setting → fail fast.
- S0.3 done: `config/app.yaml` dev/prod profile loader + `AppConfigError`; env-based CORS/limits/log removed.
- S1 adds profile sections (`plans/stage_1.md` §6): `limits.day_timezone`; `chat.*` (max_message_chars 1000, history_max_messages 40, session_ttl_minutes 120, max_sessions, classifier/answer windows, miss_registry_ttl_minutes); `kb.*` (content_dir, max_entries, max_related, max_context_chars, lead_form_path); `ip.*` (source direct|trusted_proxy|ru_proxy_hash-reserved, trusted_proxies, proxy_header); `traces.*` (dir, kb_miss_enabled, retention_days 30). `estimate_limit_per_day: 0` = unlimited.
- Open: none for S1 (trace retention = config + `scripts/maintenance/prune_traces.py`; server cron in S3).

### llm
- Purpose: transport + **provider registry** per `llm-wrapper-design`; versioned prompt **skeletons**; search adapter (Serper + native).
- **Config split (Phase A Q10 LOCKED):** `config/llm/` = **providers + optional shared transport defaults only**. Scenario bindings: **`config/estimator/tasks/`** (all `estimate_*` incl. judge/prelabel); **`config/assistant/tasks/`** (`assistant_classify`, `assistant_answer`, `smoke_*`). `PromptBuilder` + DomainCatalog for estimate prompts under `src/llm/prompts/`.
- Inputs: task name → domain task dir → provider resolve; messages; optional tools/schema.
- Outputs: text or structured object; search `{title, url, snippet}`.
- Success: live smoke per provider; schema-validated structured output; retries on transient errors.
- S1 assistant tasks: paths update to `config/assistant/tasks/` in `contracts/llm_layer.md` / manuals during Phase B.
- Open: native search; model id strings; second-provider live smoke.

### guard
- Purpose: same redaction as the widget; length caps; per-IP-hash daily counters (chat 20, estimate 1).
- Inputs: raw text, client IP (trusted proxy header).
- Outputs: `{text_redacted, redactions[]}` or reject code.
- Success: shared `tests/fixtures/pd_vectors.json` pass in Python and in the widget check (S0/S1).
- S0 PD types: PHONE, EMAIL, TELEGRAM/@username, NUMERIC_ID (long digit runs).
- S1 (→ `contracts/guard.md`): size cap from config; key = sha256(daily salt ‖ IP), salt + counters in memory, rotated at local midnight (`Europe/Moscow`); `check_and_count(ip, op)`; estimate hook `0 = unlimited`. IP resolved in `api` by `ip.source` (direct / trusted_proxy; `ru_proxy_hash` reserved). Never logs IP, hash, or salt.
- Open: in-memory counters reset on restart (accepted for MVP); widget parity stays HITL.

### content
- Purpose: business-oriented case cards and FAQ in markdown; SSOT for landing and KB (D-008, D-018).
- Commercial S0: two funnel cases — outbound lead/order scout (self-tool; generic sources only) + onsite retention assistant (catalog/FAQ/demo КП). No hackathon-reviews commercial case. Framing = problem → save/earn, not tech metrics first.
- Shapes: case front matter `{slug, title, status, tags[], demo_url?, portfolio_url?, funnel_role?}` + body; FAQ entries; `content/site/` for widget/offer blurbs, contacts, and (v1.3) lead-form copy: field labels, consent text, thanks/error texts. Bitrix mentions removed in S0.3.
- Inputs: portfolio (RO), fl_parse when allowlisted, owner answers.
- Success: every number traceable; no named scrape targets; no fake logos.
- S0 locked: slugs `order-scout` + `site-assistant`; business-first + supporting numbers; Case B direct demo URL; Case A no invented metrics / no marketplace brands in copy.
- Open (non-blocking): legal copy HITL; optional nicer demo domain.

### landing (`ai_landing/`)
- Purpose: static pages (services, two cases, FAQ/contacts, policy/consent), chat widget shell, **lead form**, Metrica. Served from RU hosting (sweb free; D-025) — same origin as `lead_form`. GitVerse Pages not used.
- Homepage: light hero; **«демо за вечер» / product-demo pitch primarily in widget**, not a heavy home section. Widget pos: «помощник для вашего сайта» (questions, assortment, demo КП).
- Constraints: separate stylesheets; **class on every styled element**. Default: no raw http/IP demo links on marketing pages («демо по запросу»).
- Widget: PD warning, JS redaction, sessionStorage of redacted text; «Оставить заявку» → link/anchor to the lead form + Telegram/email.
- Lead form (contract `lead_form.md`): works without JS (POST + redirect to thanks page) and with JS (fetch, inline result); consent unchecked by default with links to policy/consent; hidden honeypot + render timestamp; inputs masked for Metrica webvisor; no third-party form scripts.
- S0.3 probe: tech domain `*.swtest.ru`, `noindex`, placeholder legal texts marked as draft.
- Success: site_check (form posts same-origin, no secrets, consent unchecked); HITL.
- Repo: `ai_landing/` is **tracked** in this repo (D-001 amended); `site_check` is the secret guard.
- S1 widget: API base from `ai_landing/js/config.js` (dev default `http://127.0.0.1:8080`; **S3a prod** `https://api.agents-lab.ru`); `POST /chat` + sessionStorage; miss → `/lead.html` prefill; «Оценить ТЗ» → `POST /estimate` mock path (stable host). **v1.5:** drop EU `form_sent` after lead ok (D-031); clear sessionStorage locally only.
- Open: legal draft/noindex until full KB read; optional `faq.html` from content (T-S1-01).

### lead_form (RU hosting handler, `deploy/sweb/`)
- Purpose: accept the lead form POST, validate, filter spam, deliver the lead to the owner mailbox via SMTP; on SMTP failure spool and retry. D-022…D-026.
- Runtime: Python ≥ 3.11 **stdlib only**; one WSGI app + thin CGI entry (sweb CGI / mod_wsgi); same code runs on a RU VPS behind any WSGI server if the probe fails. No imports from `src/`.
- Inputs: form fields (phone required; optional email, Telegram, MAX in any combination; optional name, message; consent; honeypot; render timestamp); `Origin`/`Referer`; client IP (only hashed).
- Hosting layout: `public_html/` gets `ai_landing/` + a thin CGI entry + `.htaccess`; app dir outside webroot holds the handler package, `lead_config.json`, `.env` (0600) and `state/` (0700). S0.3: sweb site folder `/home/s/scaredmai2/agents-lab_ru/` → `public_html/` + sibling `lead_app/`; the entry resolves `../lead_app` relative to itself and adds it to `sys.path`.
- Config (D-028): tracked `deploy/sweb/lead_config.json` with `dev`/`prod` profiles — SMTP host/port/timeout, `limit_per_day` (3), `min_fill_seconds` (3), `max_form_age_hours` (24), `spool_retention_days` (14), `spool_max_files` (100), `flush_batch`, `allowed_origins` (dev: localhost list) / `site_origin` (prod, required), field length caps, `state_dir` (relative to app dir), `log_level`. Profile chosen by `APP_ENV`.
- Secrets/env: `deploy/sweb/.env` locally, `<app dir>/.env` on hosting (read by the handler itself — `SetEnv`/suexec irrelevant): `APP_ENV`, `LEAD_SMTP_USER`, `LEAD_SMTP_PASSWORD`, `LEAD_MAIL_TO`; optional `LEAD_<CONFIG_KEY>` overrides (owner permission on hosting). Process env wins over the file. Never in webroot, never logged.
- Outputs: email «Заявка #<lead_id>» to `LEAD_MAIL_TO` (from `LEAD_SMTP_USER`, Reply-To = client email if given; PD only in the body); response `{ok, lead_id}` / redirect, or an error code.
- State dir (config `state_dir`, outside webroot, 0700): daily salt + IP-hash counters (rotated daily), spool of unsent leads (one 0600 file each; deleted after send; expired after retention cap; size cap → `unavailable`), metadata log (ts, lead_id, outcome, duration — no field values, no IP).
- Retry: cron flush if available on the tariff; else bounded flush at the start of each POST.
- Sink: pluggable delivery (email now; CRM API / email-to-CRM later — D-027) behind the same form contract.
- Success: offline tests (validation, honeypot, time trap, Origin, limit, spool/retry/expiry, no PD in log, SMTP mocked); manual live-mail smoke run by the owner; HITL on hosting.
- REFINED in S0.3 (Planner): `POST /lead` (rewrite → `lead.cgi`); lead ID `YYMMDD-XXXXX`; phone → `+<digits>`; package `deploy/sweb/lead_handler/` with CLI `serve|flush|selftest`; local dev server serves `ai_landing/` + `/lead` on one origin; upload = bundle from `scripts/deploy/build_sweb_bundle.sh` via panel or SFTP. Details → `contracts/lead_form.md` § Fixed in S0.3.
- Open: probe results (owner).

### kb (S1 → `contracts/kb.md`)
- Purpose: load `content/` at start (FAQ, objections, cases by `##` section, site about/contacts); strip HTML comments + `TODO(owner)` (TODO-only entries excluded); `site` flag kept for landing only; `#lead-form` alias → `/lead.html`; tag vocabulary for the classifier.
- Retrieval (no vectors): score = tag overlap + case + topic + keyword stems; top `max_entries` + related objections (both directions via `related`); `kind=objection` boosts objections; context ≤ `max_context_chars`; returns ids + link allow-list.
- Outputs: `{entries[], ids[], links[], context_text}`; load report (counts only).
- Success: unit tests on fixture tree; real `content/` loads.

### assistant (S1 → `contracts/assistant.md`)
- Purpose: answer about the site, cases, and ordering AI development from KB only; route off-topic / provocations to refusal templates, own projects to the estimator button, KB misses to the lead form; never asks for contacts; never reveals prompt/config/internal data; never recommends blocking-bypass means.
- Pipeline: session (server-side, in-memory, TTL 2 h, ≤ 40 messages) → classify (`assistant_classify`: intent off_topic|site_kb|own_project, kind faq|objection, tags, case, off_topic_reason) → route → answer (`assistant_answer`, only for site_kb with non-empty retrieval: `{answered, reply, used_ids, miss_tag}`) → code post-checks (ids, URLs) → miss handling (template + `miss_id` + JSONL record).
- Inputs: redacted message + session id. Outputs: `{reply, intent, kind?, action, miss_id?, session_id}`.
- Templates: `content/site/assistant.md` (off_topic, provocation, own_project, kb_miss, tech_detail_miss, site_map).
- Logs: per-turn metadata (no text); KB-miss JSONL `data/traces/kb_miss/YYYY-MM-DD.jsonl` (redacted question + labels/models/tokens; no IP, no session id; **no `form_sent`**, D-031); retention 30 d. Disclosure (D-029).
- Success: offline routes with mocked LLM; live scenario set (`plans/stage_1.md` §7). Extended eval later.

### analogs / estimator / pricing / proposal
- **v1.5:** deferred / out of this repo’s MVP (D-006†, D-017†, D-020†, D-021†; D-030). Code and S2a/S2a_v2/rewrite plans may remain in git history or `refactor/estimator-rewrite` — **not** launch scope. Real КП = external service (or later reopen). Historical detail below is archive only until reopen.

### mock_estimate (S3a — REFINED)
- Purpose: thin **separate** process behind Caddy `/estimate*`; request `mode: "mock"` → immediate canned JSON (no LLM, no SSE). Swappable for external KP without touching chat.
- Location: `scripts/mock_estimate/` (stdlib HTTP server; tracked). Default port **8081** (`MOCK_ESTIMATE_PORT`). Must not be imported by `src/`.
- Inputs / outputs: see `contracts/http_api.md` § `POST /estimate`. CORS mirrors prod `site_origin` for browser widget calls.
- Limits: does **not** consume `estimate_limit_per_day` in S3a (reserved for real KP).
- Disable: stop the mock compose service / process; chat upstream unchanged; `/estimate*` may 502.
- Logging: metadata only (no `tz_text`, no IP).
- Success: local smoke + prod `POST /estimate` returns canned body; chat still healthy when mock is down.
- Open: real KP upstream swap (S4 / external); optional apex CORS (owner).

### api
- Purpose (v1.5 / S3a): FastAPI **chat service** — `/chat`, `/health` only. No lead routes. **No** `form_sent` route (D-031). Estimate is **not** in this process: Caddy `/estimate*` → mock (now) or KP (later) — D-030. CORS allowlist (owner ✅): `https://www.agents-lab.ru` **and** `https://agents-lab.ru`; `site_origin` primary = www (fail-fast). Behind Caddy: `ip.source = trusted_proxy` with trusted proxy list.
- EU deploy (S3a creates if missing): root `Dockerfile`, `compose.yaml`, `Caddyfile` for `api.agents-lab.ru` path split; `.dockerignore` already present.
- Success: TestClient chat/limits/redaction/CORS; no form_sent; prod smoke chat + mock estimate; DNS/TLS.

### landing (S3a notes)
- Prod `apiBase` = `https://api.agents-lab.ru` (bundle `--api-base` / tracked config for prod path).
- After lead ok: clear miss `sessionStorage` only — **no** EU `form_sent` fetch.
- «Оценить ТЗ»: `POST /estimate` with `mode: "mock"`; show canned `message` (+ CTA to lead).

### notify (deferred, D-024)
- Purpose: optional «новая заявка #ID» messenger ping, ID only. The lead email itself is the MVP notification.
- If built: triggered by `lead_form` (on RU hosting), not by the EU backend; outbound HTTPS from the hosting to the messenger API is unverified on sweb free. Not in S0.3.

### parser (S4 ticket — not MVP)
- Purpose (v1.5 / D-019 amended): scheduled pull of order/source text; calls **external KP** (service auth later), not in-process estimator in this monolith. May still live beside chat ops-wise; KP logic is out of process.
- Open: sources, auth/token scheme, sink, non-browser rate limits — S4 planning.

### Content sync (ops)
- MVP: edit `content/` → regenerate landing pages (skill / script) → restart or reload KB.
- After `ai_landing` split: CI copies/builds from `content/` (preferred) or webhook to reload KB. Scraping the public site is out of MVP (D-018).

### dev tools
- `dev/analogs_build` — index build with classify+tag. `dev/eval` — classifier, judge, assistant set. `dev/site_check` — landing validator (stdlib). `dev/landing_build` (optional) — markdown → static pages.
