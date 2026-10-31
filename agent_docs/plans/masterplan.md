# Masterplan — AI development marketing site + offer agent

- Version: v1.3.1 · Status: APPROVED (amended) · Date: 2026-10-31
- Changelog:
  - v1 — first frame (landing + EU backend: FAQ assistant, ТЗ estimator → КП).
  - v1.1 — APPROVED: layout D-001; landing folded into S0; tag-based analogs (no vectors); content sync strategy; minimal Cursor-rule deltas only.
  - v1.2 — APPROVED (amended): S4 post-MVP order/source parser as monolith module (~15 min schedule); estimator clarification + output modes designed in S2 for S4 reuse (D-019, D-020).
  - v1.2.1 — APPROVED (amended): mode defaults via config (site = ask_now + html_blank); HTTP flags not preset-only; max clarification rounds + after-cap → КП + lead CTA (D-021); UX never discloses analog order base (D-007).
  - v1.3 — APPROVED (amended): Bitrix24 free plan has no CRM forms / REST (checked 2026-10-31) → own lead form on RU shared hosting (sweb.ru free, SPb) → SMTP to Yandex Mail; landing leaves GitVerse Pages for the same host; new stage **S0.3** (hosting probe + trial lead); D-022…D-027 supersede D-002/D-003/D-013/D-015; Bitrix out of MVP. Amendments: two env files per deploy target, env = secrets + `APP_ENV` only, tunables in tracked config with dev/prod profiles (D-028); phone + any extra contacts (D-026); `ai_landing/` tracked (D-001); spool retention 14 d via config.
  - v1.3.1 — D-028: hosting app dir = `<site folder>/lead_app/` (sibling of `public_html/`); hosting paths refinable by Planner/Coder without Architect.

## 1. Goal

A marketing site that sells custom AI development, built on the cases of the portfolio (`/work/portfolio`, read-only), with an embedded AI assistant that (a) answers questions about the cases and about ordering AI development, (b) turns a client's ТЗ text into a preliminary КП (scope, approach, price band, timeline band), (c) points to the site **lead form** (RU hosting → owner mailbox) and to the owner's contacts. Spec: `docs/marketing_site_specs.md`; price analogs: `docs/output.csv` (confidential, gitignored).

- MVP: landing (cases as business problems, offer «демо за вечер», FAQ, contacts, policy/consent, lead form → email, Yandex Metrica) + FAQ assistant + ТЗ estimator with КП (HTML, printable to PDF). Russian only. Stages S0, S0.3, S1–S3.
- Next (S4, post-MVP): order/source **parser** as another module of the **same** backend service (not a microservice); scheduled feed into estimator in a brief mode.
- Later: CRM sink for leads, English, document upload, server-side PDF, reviews/awards, Chinese/RU LLM fallback in production, optional vector KB if content outgrows the prompt.

## 2. Spec clarifications

| Question | Answer (user, 2026-10-28 … 2026-10-31) | Decision |
|---|---|---|
| Lead capture | Bitrix24 free: no CRM forms, no REST/webhooks → own form on the landing origin, handler on RU hosting → email to owner; bot never receives contacts | D-023, D-027 |
| Lead fields | Phone required + any combination of email / Telegram / MAX; name and short message optional; consent checkbox | D-026 |
| SMTP failure | RU hosting → keep the lead in a spool outside webroot, retry later, delete after send; retention 14 d (config) | D-026 |
| Env vs config | Separate env per target (EU backend / RU hosting); env = secrets + `APP_ENV=dev|prod`; tunables (logs, limits, retention, origins) in tracked config profiles; dev = local, open CORS; prod = domain, strict CORS, HTTPS | D-028 |
| PD in chat / ТЗ | Text only; warn «не вводите ПД»; JS filter; user responsible if bypassed | D-004 |
| LLM providers | Not RU-only; OpenAI / Google / DeepSeek / Qwen / Yandex; Chinese fallback if US blocks | D-005, D-010 |
| Web search | Serper + provider-native search where available | D-010 |
| Limits | Per IP/day: 1 ТЗ analysis, 20 chat messages, 3 leads; spend capped by provider key | D-009, D-026 |
| Price | Price band + timeline: effort hours by rules + analog band + minimums; details at stage plan | D-006 |
| Analog lookup | No vector search; LLM tags + main categories; tag/category match | D-017 |
| Analog base | `docs/output.csv` (fl.ru); internal only | D-007 |
| КП format | Jinja2 → HTML (PDF via browser print); also plain-text shape for table/parser (S2+) | D-011, D-020 |
| Bot fallback | Unknown / limit → write to owner (email + Telegram) | D-009 |
| Hosting | Landing + lead handler on sweb.ru **free** (tech domain OK first); backend on EU server; probe fails → proven RU VPS, not paid sweb | D-022, D-025 |
| Repos | Root = one repo, any git remote (GitVerse / GitHub); GitVerse Pages not used; `ai_landing/` **tracked** in this repo | D-001, D-025 |
| Content sync | `content/` SSOT; scrape/webhook deferred | D-018 |
| Analytics / notify | Metrica masks chat + lead form; the lead email is the notification; messenger ping (ID only) optional later | D-014, D-024 |
| Spec change | Drop «запроси контакт»; no secrets/webhooks in frontend JS; Bitrix out of MVP | D-023, D-027 |
| Estimator modes | Config defaults; HTTP flags `clarification_policy` + `output_format`; site default ask_now + html_blank | D-020 |
| Clarification rounds | Max rounds from config (site demo default 1); remainder → КП + lead-form CTA; estimate still produced | D-021 |
| Post-MVP parser | Same service module; ~15 min schedule; feeds estimator briefly | D-019 |

## 3. Stages

| Id | Goal | Modules | Exit criterion | Verify |
|---|---|---|---|---|
| S0 | Backend foundation **and** landing MVP (done 2026-10-30) | core, llm, guard, content, landing | check.sh green; live smoke ≥1 Qwen; PD vectors; site check; (test lead → moved to S0.3) | offline + live smoke + site check + HITL |
| S0.3 | Host current `ai_landing/` on sweb free (tech domain OK) + trial lead form/handler → owner's Yandex mailbox; no CRM; probe decides sweb vs RU VPS; env/config split (D-028) incl. backend tunables → `config/app.yaml`, Bitrix settings removed | landing, lead_form, content, core | HTTPS site live; browser test lead arrives with lead ID; honeypot, limit, spool+retry work; no PD in logs; secrets outside webroot; check.sh + site_check green | probe checklist + offline tests (SMTP mocked) + manual live-mail smoke + HITL |
| S1 | FAQ assistant: KB from `content/`, chat API, widget wired, 20 msg/IP/day, owner-contact fallback | kb, assistant, api | Eval question set: answer/fallback above S1 threshold; limits+PD server-side | offline API + live eval |
| S2 | ТЗ estimator: tag taxonomy + analog index (no vectors), classify→analyse→architecture→effort, **modes**, round cap, deterministic price/time, КП HTML + plain-text, 1 estimate/IP/day, SSE status | analogs, estimator, pricing, proposal, api | Classifier ≥ baseline; judge ≥ S2 threshold; pricing unit-tested; modes + round-cap without rewrite; no analog/order-base disclosure in КП | offline + live eval |
| S3 | Launch: Docker+Caddy on EU server; real domain → RU hosting (landing + form), `api.` subdomain → EU; CORS; prod smoke; owner legal checklist | api, deploy, landing, lead_form | E2E on prod: question, КП, lead → email | prod smoke checklist |
| S4 | Post-MVP: order/source **parser** module in the same service; ~15 min schedule; brief estimator mode (`defer_in_kp` + `plain_text`) | parser, estimator, pricing, proposal, api/core | Parser runs on schedule; estimates land in agreed sink without microservice split | offline + scheduled smoke |

**S0.3 probe branch** (first step, on sweb free, before the trial form goes live): (1) static site + HTTPS (Let's Encrypt needs owner requisites in the sweb profile); (2) Python ≥ 3.11 runs as CGI (or mod_wsgi 3.11 backend); (3) outbound SMTP `smtp.yandex.ru:465` (587 as alt) with app password — run over SSH by the owner; (4) cron available; (5) `SetEnv` reaches CGI or env is stripped (suexec). (1)–(3) OK → stay on sweb free. (3) blocked, or (1)/(2) impossible → stop on sweb; landing + the **same** handler move to a proven RU VPS (keeps PD in RU, D-022). Paid sweb is not an option; Yandex Forms only as a last resort. (4) missing → retry on the next form request. (5) irrelevant by design: the handler reads its own `.env` outside webroot (D-028).

S4 is a ticket only here — full plan when that stage starts. Scheduler mechanism chosen at S4 planning.

## 4. Modules

| Module | What it does | Input | Output | Success check |
|---|---|---|---|---|
| core | settings: env (secrets + `APP_ENV`) + `config/app.yaml` profile; YAML load; metadata-only logging | env, `config/` | typed settings | fail fast on missing config (prod: site origin) |
| llm | OpenAI-compat client, registry, tasks, prompts, search (Serper + native) | task, messages, tools | text / structured / search hits | live smoke per provider |
| guard | PD redaction (= widget), size caps, IP-hash daily limits | text, client IP | redacted text or reject | shared PD vectors |
| content | case cards + FAQ + site blurbs (incl. lead-form/consent copy); SSOT for landing + KB | portfolio (RO), owner | `content/**` | same files feed both |
| landing | static site + widget, lead form markup, Metrica; served from RU hosting | `content/`, API URL | `ai_landing/` pages | site check + HITL |
| lead_form | RU-hosted handler: validate, anti-spam, email lead to owner, spool + retry on SMTP failure | form POST (same origin) | email to owner; `{ok, lead_id}` or error code | offline tests (SMTP mocked) + manual live-mail smoke + HITL |
| kb | load `content/`, pick sections for a question | `content/` | KB context | eval hits right section |
| assistant | answer from KB; unknown → owner contacts; never asks for PD | redacted dialog | reply + fallback | eval set |
| analogs | build: classify+tag `output.csv`; runtime: category+tags → aggregate band | CSV; classification | price/days band | build report; lookup tests |
| estimator | classify (+tags) → analyse → architecture → effort; modes for clarification + caller | redacted ТЗ + mode flags | structured estimate (+ open Qs per mode) | eval + judge |
| pricing | hours → ₽/weeks via rules + analog band + mins | effort, band, config | price + timeline band | unit tests |
| proposal | КП render: Jinja HTML blank and/or plain text for table row | estimate + pricing + format | HTML and/or plain text | no analog text; format matches mode |
| api | chat, estimate (SSE), health (no lead route, no Bitrix hook) | HTTP | JSON / SSE / HTML | TestClient |
| notify | deferred: optional «новая заявка #ID» ping, ID only (D-024) | lead_form event | messenger msg | fake event test |
| parser | S4: pull orders/sources on schedule; brief estimate call | external source (TBD) | ТЗ text → estimator | scheduled run; no PD leak |

Details → `agent_docs/plans/system_design.md`.

## 5. Libraries

| Library | Purpose | Stage | Status |
|---|---|---|---|
| fastapi, uvicorn[standard], pydantic, pydantic-settings, pyyaml, openai, httpx | API, settings, config, LLM transport, HTTP | S0 | installed |
| pytest, pytest-asyncio, respx, ruff, mypy, bandit, types-PyYAML (dev) | tests, gates | S0 | installed |
| jinja2 | КП templates | S2 | pending ✅ |
| lead_form: **stdlib only** (smtplib, wsgiref, json, hashlib) | nothing to install on hosting | S0.3 | n/a |
| google-genai / Yandex SDK / weasyprint | only if needed later | S1–S2 | via @Planner |
| parser / scheduler libs | S4 only | S4 | via @Planner — **not** installed now |

## 6. Folders and rule packs

Layout (D-001 amended): one repo; `ai_landing/` tracked; `deploy/sweb/.env` + `deploy/sweb/state/` ignored.

| Module | Working folders | Rule action |
|---|---|---|
| backend modules | `src/<module>/`, `config/`, `tests/…` | keep `backend-python/*`; refresh `paths-access` Project folders + `tooling` tables |
| llm prompts | `src/llm/prompts/` | keep `llm-wrapper-design.mdc` |
| proposal templates | `src/proposal/templates/` | keep `frontend-jinja2/*` for this path only |
| analogs / eval / site check | `dev/*`, `data/analogs/`, `data/eval/` | backend-python |
| content + landing | `content/**`, `ai_landing/` | `landing-site.mdc` (v1.3 draft: lead form) + skill `package-landing-case` |
| lead_form | `deploy/sweb/` (code, `lead_config.json`, `.env.example`; tracked, no secrets), `tests/unit/` (+ manual live-mail smoke) | no template — stdlib Python under backend-python gates; `pd-boundary` + `tooling` + `paths-access` drafts v1.3 |
| PD / secrets / analogs secrecy | cross-cutting | `pd-boundary.mdc` (v1.3 draft) |
| deploy | EU: `Dockerfile`, `compose.yaml`, `Caddyfile`, `scripts/deploy/`; RU hosting: `deploy/sweb/` | tooling + S0.3/S3 instructions |
| parser (S4) | `src/parser/` (when planned) | paths-access row at S4 |

Rule drafts v1.3 → `agent_docs/drafts/cursor_rules/` (+ `COPY.md`). Process/invariant rules stay.

## 7. Decisions log

- D-001 Root = backend repo; `ai_landing/` gitignored → own repo later. Why: `.cursor` paths address root `src/` / `agent_docs/`. Rejected: sibling `ai_offer_agent/` (path rewrites). *Amended v1.3: no Pages repo needed → `ai_landing/` tracked in this repo (backup + deploy source; `site_check` guards secrets).*
- D-002 No RU server. PD collection only in Bitrix24 `.ru`. **Superseded by D-022 (v1.3).**
- D-003 Lead = native Bitrix24 CRM form; no webhook URL in frontend; bot shows «Оставить заявку» + owner contacts only. **Superseded by D-023 (v1.3).**
- D-004 PD: warning + JS redaction + server `guard`; no raw user text stored; IP = daily-salted hash in memory.
- D-005 No CrewAI; explicit `llm` pipeline. Seeds from `/work/ai_price_count`.
- D-006 LLM → effort hours; code → price/timeline bands. LLM never emits final ₽. Modes (D-020) do not change this.
- D-007 `docs/output.csv` + analog index out of git and out of landing; prompts/КП get aggregates only. **UX / КП copy must never disclose** fl.ru, the order database, or that bands come from scraped bids. `.gitignore` covers `docs/**/*.csv`.
- D-008 `content/` SSOT for landing pages and KB; MVP KB = section pick into prompt, no vector DB.
- D-009 Limits: 20 chat + 1 estimate / IP-hash / day; key spend cap; exhaustion → owner contacts.
- D-010 Search: Serper + provider-native where available; capped per estimate.
- D-011 КП = Jinja2 HTML + print CSS (primary site path); plain-text output is an additional shape under D-020.
- D-012 Stateless backend, no DB in MVP; limits in memory (single worker).
- D-013 Notify: Bitrix event → backend → messenger with lead ID only; fallback Bitrix email. **Superseded by D-024 (v1.3).**
- D-014 Static HTML/CSS/vanilla JS; Metrica with webvisor masking of chat/form fields.
- D-015 Docker + Caddy on existing EU demo host; landing domain in S3; API hostname under that domain. **Superseded by D-025 (v1.3)** (EU backend part unchanged).
- D-016 Russian only in MVP.
- D-017 Analog similarity = **category + tags**, not vectors; tag list frozen in `config/`, refined in S2.
- D-018 Content sync MVP: author in `content/`; generate/update `ai_landing/`; KB reads `content/` on start. No public-site scrape in MVP.
- D-019 **Parser in monolith (S4 ticket)**, ~15 min schedule, brief estimator mode. Rejected: separate microservice.
- D-020 **Estimator modes (S2).** `clarification_policy` (`ask_now`/`defer_in_kp`) × `output_format` (`html_blank`/`plain_text`); defaults in config; HTTP exposes separate flags. Pricing stays deterministic (D-006).
- D-021 **Clarification round cap + after-cap UX.** Max rounds from config (site demo 1); leftovers → `open_questions[]`; primary estimate + bands still produced; КП / widget CTA for a detailed review. *Amended v1.3: CTA = site lead form (D-023), not Bitrix.*
- D-022 **PD localization (v1.3).** PD is collected only by the site lead form on RU shared hosting (sweb.ru, SPb DC) and delivered to a Yandex mailbox (RU); spooled leads stay on that host. The EU backend never receives PD. RU VPS only if the S0.3 probe fails (same rule). Why: Bitrix free cannot take leads; primary collection in RU (152-FZ). Rejected: handler on the EU backend (PD abroad); Bitrix paid + Market subscription.
- D-023 **Lead = own HTML form (v1.3)** on the landing origin, same-origin POST to `lead_form`; no third-party form scripts, webhooks or secrets in frontend; widget / КП CTA link to the form; bot never collects contacts. Rejected: Bitrix CRM form (paid), Bitrix open-lines chat (no contact form on free), Yandex Forms (user chose own script; last resort only).
- D-024 **Notification = the lead email (v1.3)** to the owner mailbox shown on the site. Optional messenger ping carries lead ID only, originates from `lead_form`, not in S0.3. Bitrix event hook removed from `api`; `notify` deferred.
- D-025 **Hosting (v1.3).** Landing static files + `lead_form` on sweb.ru **free** tariff (tech domain until the real domain is pointed); GitVerse Pages dropped; git remote is any host. EU host keeps Docker+Caddy backend at `api.<domain>`; CORS origin = landing origin. Probe fails → proven RU VPS (user preference over paid sweb).
- D-026 **Lead handler design (v1.3).** Python ≥ 3.11 **stdlib only**: WSGI app + CGI entry, so it runs on shared-hosting CGI and on a VPS unchanged; tracked in `deploy/sweb/`. Only a thin entry + `.htaccess` sit in `public_html`; code, `lead_config.json`, `.env` (0600) and state live outside webroot. Anti-spam: honeypot + min fill time + Origin check + daily-salted IP-hash limit (3/day) in the state dir (no raw IP); SmartCaptcha only if spam appears. SMTP failure → lead spooled as a 0600 file, retried (cron if available, else on the next request), deleted after send, expired after retention (14 d, config); spool cap 100 (config). Logs = metadata only. Fields: phone required + any of email / Telegram / MAX; name, message optional; consent.
- D-028 **Env vs config (v1.3).** One env file per deploy target: root `.env` (EU backend) and `deploy/sweb/.env` (RU hosting; on the host `<site folder>/lead_app/.env`, sibling of `public_html/`, e.g. `/home/s/scaredmai2/agents-lab_ru/lead_app/`). Concrete hosting paths and folder names are deployment details: Planner/Coder may refine them in stage plans and `manuals/deploy.md` without an Architect revision, as long as the handler and its env/state stay outside the webroot. Env carries secrets + `APP_ENV=dev|prod` only; on the RU host the owner may additionally override handler config keys via `LEAD_*` env. Tunables live in tracked config with `dev`/`prod` profiles: backend `config/app.yaml` (log level, chat/estimate limits, CORS / site origin); handler `deploy/sweb/lead_config.json` (stdlib-readable). dev = localhost, open CORS, no domain, local paths; prod = site origin required (fail fast), strict CORS, HTTPS.
- D-027 **Bitrix24 out of MVP (v1.3)** — CRM form, REST, open lines. CRM choice after S3; `lead_form` has a pluggable sink (email now; later CRM API / email-to-CRM) so the form contract stays unchanged.

## 8. Risks and open points

- S0.3: probe outcome (SMTP from free tier, Let's Encrypt needs owner requisites, `python3.11` CGI path, cron); free tier = «test mode», no support, files may be removed → repo is the source of truth; Yandex app password activation 2–3 h, possible login blocks from hosting IPs; spam; spool = PD at rest (retention, perms); placeholder legal texts + `noindex` on the tech domain; RU VPS provider TBD only if the probe fails; endpoint path, lead ID format, how the widget picks the API base URL per mode, config key names — Planner.
- S1: FAQ question set + thresholds (owner); widget history; injection refusals; widget «Оставить заявку» → form anchor.
- S2: tag vocabulary + labeling; bid outliers; rate card / minimums (owner); search cap; КП sections; D-020/D-021 wiring + lead-form CTA copy.
- S3: real domain DNS (landing on RU hosting + `api.` A-record → EU), Caddy, CORS, analog index copy, limit reset on restart; owner legal checklist (RKN notification, policy, consent naming hosting + Yandex Mail).
- S4 (ticket only): sources; auth/secrets; schedule runner; brief-КП sink; non-browser rate limits; PD redaction on source text.
- After S3: CRM for leads (Bitrix paid / amoCRM / email-to-CRM) as a `lead_form` sink.
- Legal residual (not legal advice): IP hashes on EU server and on RU hosting; Metrica; US provider ToS → switch via registry.
