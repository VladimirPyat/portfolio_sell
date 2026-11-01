# Masterplan — AI development marketing site + offer agent

- Version: v1.4 · Status: APPROVED (amended) · Date: 2026-11-01
- Changelog:
  - v1 … v1.2.1 — first frame (landing + EU backend: FAQ assistant, ТЗ estimator → КП); layout D-001; tag-based analogs D-017; content sync D-018; S4 parser ticket D-019; estimator modes + round cap via config D-020/D-021.
  - v1.3 — APPROVED (amended): Bitrix24 free has no CRM forms / REST → own lead form on RU shared hosting (sweb.ru free) → SMTP to Yandex Mail; landing on the same host; stage **S0.3**; D-022…D-027 supersede D-002/D-003/D-013/D-015; env per deploy target + tunables in config profiles (D-028); `ai_landing/` tracked.
  - v1.3.1 — D-028: hosting app dir = `<site folder>/lead_app/`; hosting paths refinable by Planner/Coder.
  - v1.4 — APPROVED (amended) after S1 Phase A: D-004 redacted KB-miss log (30 d); D-009 every message counts, CTA = lead form, `0` = unlimited estimate; D-012 in-memory sessions; S1 row (lead-form fallback, scenario live run, extended eval later); access logs without IP (D-025); **D-029** chat data-flow disclosure in policy + widget, legal checklist in S3.

## 1. Goal

A marketing site that sells custom AI development, built on the cases of the portfolio (`/work/portfolio`, read-only), with an embedded AI assistant that (a) answers questions about the cases and about ordering AI development, (b) turns a client's ТЗ text into a preliminary КП (scope, approach, price band, timeline band), (c) points to the site **lead form** (RU hosting → owner mailbox) and to the owner's contacts. Spec: `docs/marketing_site_specs.md`; price analogs: `docs/output.csv` (confidential, gitignored).

- MVP: landing (cases as business problems, offer «демо за вечер», FAQ, contacts, policy/consent, lead form → email, Yandex Metrica) + FAQ assistant + ТЗ estimator with КП (HTML, printable to PDF). Russian only. Stages S0, S0.3, S1–S3.
- Next (S4, post-MVP): order/source **parser** as another module of the **same** backend service (not a microservice); scheduled feed into estimator in a brief mode.
- Later: assistant extended eval (accuracy, model comparison, token optimisation, optional provider failover); CRM sink for leads; English; document upload; server-side PDF; reviews/awards; Chinese/RU LLM fallback in production; optional vector KB if content outgrows the prompt.

## 2. Spec clarifications

| Question | Answer (user, 2026-10-28 … 2026-11-01) | Decision |
|---|---|---|
| Lead capture | Bitrix24 free: no CRM forms / REST → own form on the landing origin, handler on RU hosting → email to owner; bot never receives contacts | D-023, D-027 |
| Lead fields | Phone required + any of email / Telegram / MAX; name, message optional; consent checkbox | D-026 |
| SMTP failure | Spool outside webroot, retry, delete after send; retention 14 d (config) | D-026 |
| Env vs config | Env per target = secrets + `APP_ENV`; tunables in tracked config profiles dev/prod | D-028 |
| PD in chat / ТЗ | Text only; warn «не вводите ПД»; JS + server redaction; only redacted KB-miss questions kept (30 d); residual risk declared, not hidden | D-004, D-029 |
| Chat data disclosure | Policy + widget tell the user where chat text goes and what is kept; contacts only via the lead form | D-029 |
| LLM providers | Not RU-only; OpenAI / Google / DeepSeek / Qwen / Yandex; Chinese fallback if US blocks | D-005, D-010 |
| Web search | Serper + provider-native search where available | D-010 |
| Limits | Per IP/day: 1 ТЗ analysis, 20 chat messages (every accepted message counts), 3 leads; spend capped by provider key | D-009, D-026 |
| Price | Effort hours by rules + analog band + minimums → price + timeline bands | D-006 |
| Analog lookup / base | No vectors; LLM tags + categories; `docs/output.csv` internal only | D-017, D-007 |
| КП format | Jinja2 → HTML (PDF via browser print); plain text for table/parser (S2+) | D-011, D-020 |
| Bot fallback | Unknown / limit → lead form `/lead.html` (redacted question prefilled on a KB miss); owner contacts secondary | D-009 |
| Hosting | Landing + lead handler on sweb.ru free; backend on EU server; probe fails → RU VPS, not paid sweb | D-022, D-025 |
| Repos / content | One repo, any remote; `ai_landing/` tracked; `content/` SSOT, no scrape | D-001, D-018 |
| Analytics / notify | Metrica masks chat + lead form; the lead email is the notification | D-014, D-024 |
| Estimator modes / rounds | Config defaults; HTTP flags; max rounds from config, remainder → КП + lead-form CTA | D-020, D-021 |
| Post-MVP parser | Same service module; ~15 min schedule | D-019 |

## 3. Stages

| Id | Goal | Modules | Exit criterion | Verify |
|---|---|---|---|---|
| S0 | Backend foundation **and** landing MVP (done 2026-10-30) | core, llm, guard, content, landing | check.sh green; live smoke ≥1 Qwen; PD vectors; site check | offline + live smoke + site check + HITL |
| S0.3 | Landing on sweb free + lead form/handler → Yandex mailbox; probe sweb vs RU VPS; env/config split (done 2026-10-31) | landing, lead_form, content, core | HTTPS site live; test lead arrives with lead ID; honeypot, limit, spool+retry; no PD in logs; secrets outside webroot | probe + offline (SMTP mocked) + live-mail smoke + HITL |
| S1 | FAQ assistant: KB from `content/`, `/chat` API with server-side sessions, widget wired on all pages; fallback = lead form with prefilled redacted question; «Оценить ТЗ» client-side stub; 20 msg/IP/day; KB-miss log (D-004); policy/widget disclosure text (D-029, owner reviews) | core, guard, llm, kb, assistant, api, content, landing | offline gates green; PD + limits server-side (no IP in logs/traces); ~10–12 live scenarios behave (stage_1 §7); widget E2E HITL | offline API + live scenario run + HITL |
| S2 | ТЗ estimator: tags + analog index, classify→analyse→architecture→effort, **modes**, round cap, deterministic price/time, КП HTML + plain text, 1 estimate/IP/day, SSE status | analogs, estimator, pricing, proposal, api | classifier ≥ baseline; judge ≥ S2 threshold; pricing unit-tested; no analog disclosure in КП | offline + live eval |
| S3 | Launch: Docker+Caddy on EU server; real domain → RU hosting, `api.` → EU; CORS; access logs without IP; trace prune cron; prod smoke; owner legal checklist (D-029) | api, deploy, landing, lead_form | E2E on prod: question, КП, lead → email; legal checklist done or consciously deferred by owner | prod smoke checklist |
| S4 | Post-MVP: order/source **parser** module in the same service; brief estimator mode | parser, estimator, pricing, proposal, api/core | parser runs on schedule; estimates land in agreed sink | offline + scheduled smoke |

S0.3 probe outcome is recorded in the S0.3 plan / `manuals/deploy.md`; rule kept: probe fails → landing + the same handler move to a RU VPS (PD stays in RU, D-022). Extended assistant eval is a later stage (§1 Later). S4 is a ticket only.

## 4. Modules

| Module | What it does | Input | Output | Success check |
|---|---|---|---|---|
| core | settings: env (secrets + `APP_ENV`) + `config/app.yaml` profile; metadata-only logging | env, `config/` | typed settings | fail fast on bad config |
| llm | OpenAI-compat client, registry, tasks, prompts, search | task, messages, tools | text / structured / search hits | live smoke per provider |
| guard | PD redaction (= widget), size caps, IP-hash daily limits | text, client IP | redacted text or reject | shared PD vectors |
| content | cases + FAQ + objections + site blurbs (lead-form, consent, policy copy); SSOT for landing + KB | portfolio (RO), owner | `content/**` | same files feed both |
| landing | static site + widget, lead form markup, Metrica; RU hosting | `content/`, API URL | `ai_landing/` pages | site check + HITL |
| lead_form | RU-hosted handler: validate, anti-spam, email lead, spool + retry | form POST (same origin) | email; `{ok, lead_id}` / error | offline tests + live-mail smoke |
| kb | load `content/`, pick entries for a question | `content/` | KB context | scenario run hits right entry |
| assistant | classify → answer from KB; miss → lead-form CTA + miss log; never asks for PD | redacted message + session | reply + action | live scenarios |
| analogs | build: classify+tag CSV; runtime: category+tags → band | CSV; classification | price/days band | build report; lookup tests |
| estimator | classify (+tags) → analyse → architecture → effort; modes | redacted ТЗ + mode flags | structured estimate | eval + judge |
| pricing | hours → ₽/weeks via rules + band + mins | effort, band, config | price + timeline band | unit tests |
| proposal | КП render: HTML blank and/or plain text | estimate + pricing + format | HTML / text | no analog text |
| api | chat, miss `form_sent`, estimate (SSE), health; no lead route | HTTP | JSON / SSE / HTML | TestClient |
| notify | deferred: lead-ID-only ping (D-024) | lead_form event | messenger msg | fake event test |
| parser | S4: pull sources on schedule; brief estimate call | external source (TBD) | ТЗ text → estimator | scheduled run; no PD leak |

Details → `agent_docs/plans/system_design.md`.

## 5. Libraries

| Library | Purpose | Stage | Status |
|---|---|---|---|
| fastapi, uvicorn[standard], pydantic, pydantic-settings, pyyaml, openai, httpx | API, settings, config, LLM transport | S0 | installed |
| pytest, pytest-asyncio, respx, ruff, mypy, bandit, types-PyYAML (dev) | tests, gates | S0 | installed |
| jinja2 | КП templates | S2 | pending ✅ |
| lead_form: **stdlib only** | nothing to install on hosting | S0.3 | n/a |
| google-genai / Yandex SDK / weasyprint; parser / scheduler libs | only if needed | S1–S4 | via @Planner |

## 6. Folders and rule packs

Layout (D-001 amended): one repo; `ai_landing/` tracked; `deploy/sweb/.env` + `deploy/sweb/state/` + `data/traces/` ignored.

| Module | Working folders | Rule action |
|---|---|---|
| backend modules | `src/<module>/`, `config/`, `tests/…`, `scripts/maintenance/` | `backend-python/*`; `paths-access` + `tooling` tables |
| llm prompts | `src/llm/prompts/` | `llm-wrapper-design.mdc` |
| proposal templates | `src/proposal/templates/` | `frontend-jinja2/*` for this path only |
| analogs / eval / site check / landing build | `dev/*`, `data/analogs/`, `data/eval/` | backend-python |
| content + landing | `content/**`, `ai_landing/` | `landing-site.mdc` + skill `package-landing-case` |
| lead_form | `deploy/sweb/`, `tests/unit/` | no template — stdlib Python under backend-python gates |
| PD / secrets / analogs secrecy | cross-cutting | `pd-boundary.mdc` (v1.4 draft: KB-miss exception, no IP in any log, disclosure) |
| deploy | EU: `Dockerfile`, `compose.yaml`, `Caddyfile`, `scripts/deploy/`; RU: `deploy/sweb/` | tooling (v1.4 draft: `--no-access-log`) + stage instructions |
| parser (S4) | `src/parser/` (when planned) | paths-access row at S4 |

Rule drafts v1.4 → `agent_docs/drafts/cursor_rules/` (+ `COPY.md`).

## 7. Decisions log

- D-001 Root = backend repo. *Amended v1.3: `ai_landing/` tracked here (backup + deploy source; `site_check` guards secrets).* Rejected: sibling repo (path rewrites).
- D-002 / D-003 / D-013 / D-015 — Bitrix / no-RU-server / GitVerse era. **Superseded by D-022…D-025 (v1.3).**
- D-004 PD: warning + JS redaction + server `guard`; no raw (pre-guard) user text stored; IP = daily-salted hash in memory. *Amended v1.4:* the only user text kept server-side is the **redacted** question of a KB miss + a `form_sent` marker in `data/traces/kb_miss/` (EU), retention **30 d** (config), pruned by script (cron in S3); no IP, IP hash or other request metadata in the record; all other turns metadata only. Residual risk: regex redaction misses names, addresses, company names → layered mitigation (widget warning, client + server redaction, minimisation, 30 d retention, disclosure D-029). Rejected: no miss log (FAQ cannot grow); 90 d (owner chose 30).
- D-005 No CrewAI; explicit `llm` pipeline. Seeds from `/work/ai_price_count`.
- D-006 LLM → effort hours; code → price/timeline bands. LLM never emits final ₽.
- D-007 `docs/output.csv` + analog index out of git and landing; prompts/КП get aggregates only; UX never discloses fl.ru, the order base, or scraped bids.
- D-008 `content/` SSOT for landing and KB; MVP KB = entry pick into prompt, no vector DB.
- D-009 Limits: 20 chat + 1 estimate / IP-hash / day; key spend cap. *Amended v1.4:* every accepted chat message counts (size-rejected ones do not); exhaustion → lead-form CTA (`/lead.html`), owner contacts secondary; `estimate_limit_per_day: 0` = unlimited (S2 hook; default 1).
- D-010 Search: Serper + provider-native; capped per estimate.
- D-011 КП = Jinja2 HTML + print CSS; plain text is an extra shape (D-020).
- D-012 No DB in MVP. *Amended v1.4:* in-memory state = limits + server-side chat sessions (history cap, TTL, LRU cap) + KB-miss registry; single uvicorn worker; restart loses sessions and limits (accepted).
- D-014 Static HTML/CSS/vanilla JS; Metrica with webvisor masking of chat/form fields.
- D-016 Russian only in MVP.
- D-017 Analog similarity = category + tags, no vectors; tag list frozen in `config/`, refined in S2.
- D-018 Content sync: author in `content/` → `ai_landing/`; KB reads `content/` on start; no scrape.
- D-019 Parser in monolith (S4 ticket), ~15 min schedule. Rejected: microservice.
- D-020 Estimator modes: `clarification_policy` × `output_format`; defaults in config; HTTP flags; pricing deterministic.
- D-021 Clarification round cap (site 1); leftovers → `open_questions[]`; estimate still produced; CTA = lead form.
- D-022 **PD localization.** PD collected only by the lead form on RU hosting → Yandex mailbox (RU); spool stays on that host; EU backend never receives contacts. RU VPS if sweb fails. Rejected: handler on EU backend; Bitrix paid.
- D-023 **Lead = own HTML form** on the landing origin, same-origin POST; no third-party form scripts / webhooks / secrets in frontend; widget + КП link to the form. Rejected: Bitrix forms, Yandex Forms (last resort).
- D-024 **Notification = the lead email**; optional messenger ping carries lead ID only; `notify` deferred.
- D-025 **Hosting.** Landing + `lead_form` on sweb.ru free; EU Docker+Caddy backend at `api.<domain>`; CORS origin = landing origin. Probe fails → RU VPS. *Amended v1.4:* no client IP in any log — uvicorn `--no-access-log` + own metadata-only access log; Caddy log format without client IP (S3).
- D-026 **Lead handler.** Python ≥ 3.11 stdlib WSGI + CGI entry in `deploy/sweb/`; only thin entry + `.htaccess` in webroot; honeypot + min fill time + Origin + IP-hash 3/day; SMTP failure → 0600 spool, retry, delete after send, retention 14 d, cap 100 (config); metadata-only logs; phone required + any of email / Telegram / MAX.
- D-027 **Bitrix24 out of MVP**; `lead_form` has a pluggable sink for a later CRM.
- D-028 **Env vs config.** One env per target: root (EU backend) and `deploy/sweb/` (RU; on host `<site folder>/lead_app/`, outside webroot). Env = secrets + `APP_ENV`; tunables in tracked `config/app.yaml` / `deploy/sweb/lead_config.json` (dev/prod); owner may override handler keys via `LEAD_*` on the host. Hosting paths refinable by Planner/Coder.
- D-029 **Chat data-flow disclosure (v1.4).** Privacy policy (`/policy.html`) and the widget (pre-send note + policy link) state in plain words: chat / ТЗ text is masked in the browser and on the server, then goes to the EU backend and to LLM providers (named in the policy; may be outside RU); dialog history kept in memory for a short time (config, ~2 h); redacted text of unanswered questions kept up to 30 d to improve the FAQ, then deleted; IP not stored (daily hash in memory only); automatic masking catches phones / emails / handles but **not** names or addresses — users are asked not to enter PD; contacts go only through the lead form (RU hosting → Yandex Mail). Copy must not overclaim («ПД не попадают в модель» is not guaranteed). Why: redaction cannot be perfect; a declared policy gives the user a clear rule (plan A), layered technical mitigation is plan B, and the published policy + minimisation are evidence of good faith. **Not a legal guarantee:** owner reviews wording, legal check recommended; RKN operator notification and cross-border transfer notification (EU server, LLM providers) are on the S3 owner checklist. Rejected: silent reliance on redaction only.

## 8. Risks and open points

- S1: owner reviews policy / widget disclosure copy (D-029) and content privacy answers (30 d); provider = Qwen, OpenAI reserve by config (no auto failover); miss record must not carry linkable ids beyond `miss_id` (Planner checks `session_id` in the JSONL).
- S2: tag vocabulary + labeling; bid outliers; rate card / minimums (owner); search cap; КП sections; D-020/D-021 wiring + lead-form CTA copy.
- S3: DNS (landing on RU hosting + `api.` → EU), Caddy (no client IP in logs), CORS, Dockerfile with `tzdata`, single worker, prune cron, analog index copy, limit reset on restart; ticket T-S1-01 `faq.html` from content (deterministic `dev/landing_build/`, may run earlier standalone); owner legal checklist: RKN notification, cross-border transfer notification, final policy + consent naming hosting, Yandex Mail, EU server and LLM providers.
- S4 (ticket): sources; auth/secrets; schedule runner; brief-КП sink; non-browser rate limits; PD redaction on source text.
- After S3: CRM for leads as a `lead_form` sink; extended assistant eval stage.
- Legal residual (not legal advice): unredacted names/addresses may reach the EU server and LLM providers despite warnings; IP hashes in memory (EU) and on RU hosting; Metrica; US provider ToS → switch via registry. Mitigation = D-004 + D-029, not elimination.
