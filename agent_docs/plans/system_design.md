# System design

Status: DRAFT (Architect v1.3, 2026-10-31) · Planner notes 2026-10-30 (stage 0): Qwen flash (smoke/assistant) + plus (TZ later) via YAML; **no jinja2 in S0**; commercial cases = outbound order-scout + onsite site-assistant; demo-offer primarily in widget; landing = static HTML + class-based CSS. Planner notes 2026-10-31 (stage 1): kb / assistant / api chat / guard limits / core config sections / widget refined — details in `plans/stage_1.md` and contracts `kb.md`, `assistant.md`, `http_api.md`, `guard.md`, `content.md`, `llm_layer.md`; D-004 / D-012 / D-029 folded into masterplan v1.4 (KB-miss log 30 d, in-memory sessions, disclosure). Planner notes 2026-11-01 (stage 2a): estimator rebuilt as profile (facts) → code rules → blocks → work items → code stack + scoring; analogs = self-check; S2 split S2a / S2b (pending masterplan update) — details `plans/stage_2a.md`, contracts `project_profile.md`, `scoring.md`, `estimate_pipeline.md`. Planner notes 2026-11-15 (stage 2a_v2): composer + units + R1–R4 replace blocks/items mainline; KpDocument plain-text; KP judge eval; Phase 1/2 clarifications+research — `plans/stage_2a_v2.md`, `kp_document.md`. Planner notes 2026-11-15 (estimator rewrite, Phase A amended²): **PARTIAL** + `domain/` ← `application/` ← `adapters/`; **Config SSOT** — categories (`is_rejected`), components, units/rates in YAML/JSON only; `DomainCatalog` + `PromptBuilder`; no runtime MD rule parse; EST2-001…005 — `plans/stage_2a_v2_estimator_rewrite.md` §8. Frame → `agent_docs/plans/masterplan.md` (v1.3 APPROVED amended; env/config split D-028). Changelog: v1.2 — modes D-020, parser D-019; v1.2.1 — config defaults, HTTP flags, clarification round cap D-021; **v1.3 — Bitrix removed (D-027); lead form on RU hosting → email (D-022…D-026); landing on sweb, not GitVerse Pages; new module `lead_form`; `notify` deferred.**

## Data flow

```mermaid
flowchart LR
  subgraph Browser
    L[Landing pages] --> W[Chat widget<br/>warning + JS PD filter]
    L --> F[Lead form<br/>consent, honeypot]
    L --> M[Yandex Metrica<br/>inputs masked]
  end
  subgraph RU["RU shared hosting (sweb free, SPb) — probe fail → RU VPS"]
    S[static ai_landing/]
    LF[lead_form<br/>stdlib WSGI/CGI]
    SP[(state dir outside webroot<br/>spool, IP-hash counters, meta log)]
  end
  S --> L
  F -- same-origin POST, PD --> LF
  LF -- SMTP 465 --> YM[(Yandex Mail, RU<br/>owner mailbox)]
  LF <--> SP
  W -- redacted text + session_id, HTTPS, CORS --> A[api<br/>EU server, Caddy]
  F -. after ok: form_sent(miss_id), no PD .-> A
  AS --> TR[(data/traces/kb_miss<br/>redacted miss question, 30 d)]
  A --> G[guard<br/>redact again, caps, IP-hash limits]
  G --> AS[assistant] --> KB[kb<br/>content/]
  G --> E[estimator<br/>modes] --> P[pricing] --> PR[proposal<br/>html_blank / plain_text]
  P --> AN[analogs index<br/>category + tags → aggregates]
  AS & E --> LLM[llm<br/>provider registry, search]
  C[content/ SSOT] --> L
  C --> KB
  PAR[parser S4<br/>~15 min schedule] -. brief mode .-> G
```

PD boundary (D-022): names/phones/emails/messenger handles exist only in the lead form, the `lead_form` handler on RU hosting (in memory per request; on disk only as a spooled lead awaiting retry), and the owner's Yandex mailbox. The EU backend never receives PD: the widget and `guard` redact chat/ТЗ text; the backend stores no raw (pre-guard) user text and logs metadata only — the single exception (D-004 v1.4) is the **redacted** question of a KB miss in `data/traces/kb_miss/` (30 d; no session id or other linkable id beyond `miss_id`); in-memory sessions hold redacted turns (TTL 2 h). Regex masking misses names / addresses → disclosed in policy + widget (D-029), never overclaimed. IP: browser → EU API directly (option A); only a daily-salted hash in memory; uvicorn access log off, own access log without IP; no IP / hash in any log. `lead_form` keeps IP only as a daily-salted hash in its state dir (salt rotated daily, old counters deleted). The analog base never leaves the backend except as numeric bands.

Content sync (D-018): `content/` is the single source. Landing pages are generated or hand-synced from it; KB loads it at process start. No public-site scrape in MVP.

Estimator modes (D-020, D-021): config holds defaults (site = `ask_now` + `html_blank`) and `max_clarification_rounds` (site demo default 1). HTTP estimate request may override with separate flags; omit → config. After round cap, remainder deferred into КП + lead-form CTA; primary bands still produced. Never disclose analog/order base to the client (D-007).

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
- S1 widget: API base from `ai_landing/js/config.js` (dev default `http://127.0.0.1:8080`; prod value written by the bundle script flag); `POST /chat` with `session_id` kept in sessionStorage; reply rendered as text with only `[text](/path|https://…)` anchors; `action = feedback_form` → stores `{miss_id, session_id, question}` in sessionStorage and opens `/lead.html` in the same tab; `action = estimator` → highlights the «Оценить ТЗ» button; «Оценить ТЗ» is client-side only (neutral stub text from `content/site/widget.md`, no backend call); `limit_chat` / errors → lead-form CTA + contacts. `lead_form.js`: prefill `message` (editable) from the pending miss; after `ok` → `POST /chat/miss/{miss_id}/form_sent {session_id}` (no form values), then clear the key; API failure ignored.
- Open: owner legal/consent/PD requisites before the real domain; widget on every page vs index only (S1 question); `faq.html` regeneration from content (`site: true`) timing.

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
- Logs: per-turn metadata (no text); KB-miss JSONL `data/traces/kb_miss/YYYY-MM-DD.jsonl` (redacted question, labels, models, prompt versions, tokens; no IP, no session id) + `form_sent` marker; retention 30 d via prune script. Disclosure (D-029): widget pre-send note + `/policy.html` «Чат-помощник» section.
- Success: offline routes with mocked LLM; live scenario set (`plans/stage_1.md` §7). Extended eval later.

### analogs
- Purpose: **no vector search (D-017)**; **self-check, not the price source** (S2a; config `pricing.primary: effort | analogs`, default `effort`). Dev build (`dev/analogs_build`) from `docs/output.csv`: run the same `estimate_profile` step on each description → category = `task_types.primary`, tags = secondary task types + integrations + interface + data formats + PD / load signals; parse bids: `budget_max`, `timeline_max_days`, `responses_count` (bid min is junk — ignored); store `{id, ai_scope, category, tags[], budget_max, timeline_max_days, responses}` in `data/analogs/` — **no title / description / url in the index**.
- Runtime: same category (fallback: same family), rank by tag Jaccard, top-K → `{n_similar, median_budget_max, median_days_max, responses_total, confidence}`; ratios vs our estimate → internal `review_flag: above_market` (`scoring.md`).
- Success: build report (rows, excluded `no_ai` / `out_of_scope`, per-category counts); lookup tests; empty set → `confidence = low`, estimate unaffected.
- Open: delivery of the index to the EU server (S3).

### estimator
- **S2a_v2 (mainline behavior):** classify/facts (LLM) → profile rules + gate (code) → **composer** (type template + tag rules → units) → stack by units → `pricing` (R1–R4) → risk gate → questions/defaults → **KpDocument** fill → plain-text render. Phase 1: research stub (`custom_unit` / complex mode) must actually fire for unmatched/`free` (EST2-002); Phase 2: clarifications + research+search. Contracts `project_profile.md`, `estimate_pipeline.md`, `scoring.md`, `kp_document.md`. Product plan `plans/stage_2a_v2.md`.
- **Package rewrite (Phase A → `plans/stage_2a_v2_estimator_rewrite.md` §5 Simplified A + §7.0 Q3):** **PARTIAL** replacement. Layers: `domain/` ← `application/` ← `adapters/`. Kickoff: quarantine current tree under temporary `legacy/` (read-as-example only); rewrite exit: **`mv legacy/ → .trash/`** (no permanent legacy; blocks/items die). Enums+dataclasses in few domain modules; **no `src/estimator/contracts/`**. Public API: `estimate` + `run_estimate` aliases.
  - `domain/` — models, profile derive/gate, composition, stack, risks, catalog; no `llm` / `proposal` / loaders.
  - `application/` — service, ports, policies, `PromptBuilder`, **`build_kp_inputs`** (typed slot payload for proposal).
  - `adapters/` — llm_profile, input_prep, pricing/analogs/config_loader. **Q5:** fill/render only at composition root. **Q6:** wire `estimate_modules` (gated ≤1–2 catalog extras) + `estimate_kp_slots` (mandatory texts) via `config/estimator/tasks/` + PromptBuilder.
  - **Config SSOT (§8):** (1) **`categories.csv` (preferred)** or YAML — `is_rejected`, **`modality`+`mode` on each row** (no type_matrix); (2) components CSV/YAML; (3) units + separate rates YAML. Flat tables CSV|YAML → same DomainCatalog; nested rules stay YAML. Tags/stack/risks/limits/derived; tasks under `config/estimator/tasks/`; `config/llm/` = providers only. No MD rule parse; no business catalogs in Python.
  - **Retain:** input redaction core, pricing curve **algorithms**, analogs aggregates, composer idea. **Adapt:** YAML schemas + profile/modules/slots prompt skeletons. **Discard:** draft legacy `stack_catalog.yaml`, fabricated stack; blocks/items with legacy→`.trash/`.
  - **Must-fix (EST2-001…005):** question_key safety; `custom_unit` for free/unmatched; no synthetic stack; typed config validation; strict LLM DTOs.
  - Internal context = frozen dataclasses/enums; wire/config/LLM = Pydantic. Hours in `pricing/`; KP render in `proposal/` (outside domain).
- **S2a legacy:** isolate under `legacy/`, then remove — not ported into `domain/`.
- Modes (D-020) + round cap (D-021): clarification UX only. CLI in 2a_v2; API / SSE in S2b.
- Success: goldens + EST2 + Config SSOT load-time checks; EST-001 PD tests; no fabricated stack; KP without hour tables; D-007/D-006; `check.sh` green.
- Open: remaining Phase A questions in rewrite plan §9; SSE (S2b); T-1 deferred.

### pricing
- Purpose: deterministic hours → ₽ / calendar from **units** + rate classes. Modes must not move final ₽ into the LLM. Analogs internal only (D-007).
- **S2a_v2 / rewrite Config SSOT:** `units.yaml` + R1–R4 / org rates (+ calendar/stage/reserve coeffs in rates or `policy.yaml`); √/anchor **formulas** in code, **numbers** in YAML; KP term/price strings only (`scoring.md`). Unit keys globally unique (PRICE-001). Loaded into estimator `DomainCatalog` via pricing adapter.
- **S2a legacy:** `catalog.yaml` items × adds × k_agent — not extended as mainline.
- Success: unit tests; determinism; fixture bands for samples a/b/c.

### proposal
- Purpose: map estimate → **KpDocument** → render by `output_format`.
  - **S2a_v2 `plain_text`:** deterministic template from JSON (port of `drafts/kp_samples/render_kp_text.py`); no LLM on assembly (`kp_document.md`).
  - **`html_blank`:** Jinja2 HTML + print CSS — **S2b** (jinja2 still pending ✅); existing blank files may stay as drafts.
- Short LLM slot texts only for IO / proposals / optional risk snippets; structural fields from code. Never name fl.ru / bids (D-007).
- Success (2a_v2): golden render for sample kp.json; pipeline KP has no per-module hours; empty risks omit §4.

### api
- Purpose: FastAPI: chat, estimate (SSE then КП for site mode), health. CORS by `APP_ENV` (D-028): dev open (local only); prod = `site_origin` only (RU hosting domain; tech domain during S0.3). No lead route, no Bitrix hook (D-023, D-024).
- Estimate request: optional fields `clarification_policy`, `output_format` (omit → config defaults: site `ask_now` + `html_blank`). Not a single preset-only enum. Clarification rounds governed by server config (`max_clarification_rounds`), not a client-chosen unlimited loop.
- S0: `health` only.
- S1 (→ `contracts/http_api.md`): `POST /chat {message, session_id?}` → `{reply, intent, kind?, action, miss_id?, chat_left, session_id}`; errors `empty` 400, `invalid` 400, `too_long` 413, `limit_chat` 429, `provider_unavailable` 503, `internal` 500; `POST /chat/miss/{miss_id}/form_sent {session_id}` → 200 / 404; CORS methods GET/POST/OPTIONS; client IP via `ip.source`; uvicorn `--no-access-log` + own metadata access middleware; single worker.
- Success: TestClient for limits, redaction, routes, errors, CORS, no text/IP in logs (S1); S2 covers flag overrides, defaults, round-cap → КП.

### notify (deferred, D-024)
- Purpose: optional «новая заявка #ID» messenger ping, ID only. The lead email itself is the MVP notification.
- If built: triggered by `lead_form` (on RU hosting), not by the EU backend; outbound HTTPS from the hosting to the messenger API is unverified on sweb free. Not in S0.3.

### parser (S4 ticket — not MVP)
- Purpose: another module of the **same** service (D-019); on a schedule (~every 15 minutes, low load) pull order/source text, run through `guard`, call estimator in brief mode (`defer_in_kp` + `plain_text`, no SSE UX), land result in an agreed sink (TBD at S4).
- Inputs / adapters / scheduler: open — chosen at S4 planning; no libraries installed until then.
- Success (S4): scheduled run; reuses estimator/proposal without rewrite; PD boundary holds for source text.
- Open: sources, auth, sink, rate limits for non-browser callers.

### Content sync (ops)
- MVP: edit `content/` → regenerate landing pages (skill / script) → restart or reload KB.
- After `ai_landing` split: CI copies/builds from `content/` (preferred) or webhook to reload KB. Scraping the public site is out of MVP (D-018).

### dev tools
- `dev/analogs_build` — index build with classify+tag. `dev/eval` — classifier, judge, assistant set. `dev/site_check` — landing validator (stdlib). `dev/landing_build` (optional) — markdown → static pages.
