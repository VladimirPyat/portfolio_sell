# Masterplan — AI development marketing site + offer agent

- Version: v1.2.1 · Status: APPROVED (amended) · Date: 2026-10-30
- Changelog:
  - v1 — first frame (landing + EU backend: FAQ assistant, ТЗ estimator → КП).
  - v1.1 — APPROVED: layout D-001; landing folded into S0; tag-based analogs (no vectors); content sync strategy; minimal Cursor-rule deltas only.
  - v1.2 — APPROVED (amended): S4 post-MVP order/source parser as monolith module (~15 min schedule); estimator clarification + output modes designed in S2 for S4 reuse (D-019, D-020).
  - v1.2.1 — APPROVED (amended): mode defaults via config (site = ask_now + html_blank); HTTP flags not preset-only; max clarification rounds + after-cap → КП + Bitrix CTA (D-021); UX never discloses analog order base (D-007).

## 1. Goal

A marketing site that sells custom AI development, built on the cases of the portfolio (`/work/portfolio`, read-only), with an embedded AI assistant that (a) answers questions about the cases and about ordering AI development, (b) turns a client's ТЗ text into a preliminary КП (scope, approach, price band, timeline band), (c) points to a separate lead form (Bitrix24) and to the owner's contacts. Spec: `docs/marketing_site_specs.md`; price analogs: `docs/output.csv` (confidential, gitignored).

- MVP: landing (cases as business problems, offer «демо за вечер», FAQ, contacts, policy/consent, Bitrix24 lead form, Yandex Metrica) + FAQ assistant + ТЗ estimator with КП (HTML, printable to PDF). Russian only. Stages S0–S3.
- Next (S4, post-MVP): order/source **parser** as another module of the **same** backend service (not a microservice); scheduled feed into estimator in a brief mode.
- Later: English, document upload, server-side PDF, reviews/awards, Chinese/RU LLM fallback in production, optional vector KB if content outgrows the prompt.

## 2. Spec clarifications

| Question | Answer (user, 2026-10-28 / 2026-10-30) | Decision |
|---|---|---|
| Lead capture | Separate form → Bitrix24 CRM (free plan); bot never receives contacts | D-003 |
| PD in chat / ТЗ | Text only; warn «не вводите ПД»; JS filter; user responsible if bypassed | D-004 |
| LLM providers | Not RU-only; OpenAI / Google / DeepSeek / Qwen / Yandex; Chinese fallback if US blocks | D-005, D-010 |
| Web search | Serper + provider-native search where available | D-010 |
| Limits | Per IP/day: 1 ТЗ analysis, 20 chat messages; spend capped by provider key | D-009 |
| Price | Price band + timeline: effort hours by rules + analog band + minimums; details at stage plan | D-006 |
| Analog lookup | No vector search; LLM tags + main categories; tag/category match | D-017 |
| Analog base | `docs/output.csv` (fl.ru); internal only | D-007 |
| КП format | Jinja2 → HTML (PDF via browser print); also plain-text shape for table/parser (S2+) | D-011, D-020 |
| Bot fallback | Unknown / limit → write to owner (email + Telegram) | D-009 |
| Hosting | GitVerse Pages + 2nd-level domain; EU server (Caddy later) | D-002, D-015 |
| Repos | Root = backend repo; `ai_landing/` gitignored, own repo later | D-001 |
| Content sync | `content/` SSOT; scrape/webhook deferred | D-018 |
| Analytics / notify | Yandex Metrica; messenger notify without PD | D-013, D-014 |
| Spec change | Drop «запроси контакт»; no Bitrix webhook URL in frontend JS | D-003 |
| Estimator modes | Config defaults; HTTP flags `clarification_policy` + `output_format`; site default ask_now + html_blank | D-020 |
| Clarification rounds | Max rounds from config (site demo default 1); remainder → КП + Bitrix CTA; estimate still produced | D-021 |
| Post-MVP parser | Same service module; ~15 min schedule; feeds estimator briefly | D-019 |

## 3. Stages

| Id | Goal | Modules | Exit criterion | Verify |
|---|---|---|---|---|
| S0 | Backend foundation **and** landing MVP: uv, wrappers, settings, LLM registry, guard; `content/` cases+FAQ shell; static `ai_landing/` (offer, cases, FAQ, contacts, policy/consent, Bitrix form, Metrica mask, widget shell with JS PD filter) | core, llm, guard, content, landing | `scripts/dev/check.sh` green; live smoke ≥ 2 providers; PD vectors pass; site check green; test lead in Bitrix24 | offline + live smoke + site check + HITL |
| S1 | FAQ assistant: KB from `content/`, chat API, widget wired, 20 msg/IP/day, owner-contact fallback | kb, assistant, api | Eval question set: answer/fallback above S1 threshold; limits+PD server-side | offline API + live eval |
| S2 | ТЗ estimator: tag taxonomy + analog index (no vectors), classify→analyse→architecture→effort, **modes** (config defaults + HTTP flags), max clarification rounds, deterministic price/time, КП HTML + plain-text path, 1 estimate/IP/day, SSE status | analogs, estimator, pricing, proposal, api | Classifier ≥ baseline; judge ≥ S2 threshold; pricing unit-tested; modes + round-cap without rewrite; no analog/order-base disclosure in КП | offline + live eval |
| S3 | Launch: Docker+Caddy on EU server, domain+CORS, no-PD notify, prod smoke, owner legal checklist; optional publish path for `ai_landing/` → own repo | api, notify, deploy, landing | E2E on prod: question, КП, lead → CRM + notify | prod smoke checklist |
| S4 | Post-MVP: order/source **parser** module in the same service; schedule ~every 15 min (low load); feed ТЗ into estimator in brief mode (`defer_in_kp` + `plain_text`, no SSE UX) | parser, estimator, pricing, proposal, api/core | Parser runs on schedule; estimates land in agreed sink without microservice split | offline + scheduled smoke |

S4 is a ticket only here — full plan when that stage starts. Scheduler mechanism (APScheduler / cron / entrypoint loop) chosen at S4 planning.

## 4. Modules

| Module | What it does | Input | Output | Success check |
|---|---|---|---|---|
| core | settings, YAML load, metadata-only logging | env, `config/` | typed settings | fail fast on missing config |
| llm | OpenAI-compat client, registry, tasks, prompts, search (Serper + native) | task, messages, tools | text / structured / search hits | live smoke per provider |
| guard | PD redaction (= widget), size caps, IP-hash daily limits | text, client IP | redacted text or reject | shared PD vectors |
| content | case cards + FAQ markdown; SSOT for landing + KB | portfolio (RO), owner | `content/**` | same files feed both |
| landing | static site + widget, Bitrix form, Metrica | `content/`, API URL | `ai_landing/` pages | site check + HITL |
| kb | load `content/`, pick sections for a question | `content/` | KB context | eval hits right section |
| assistant | answer from KB; unknown → owner contacts; never asks for PD | redacted dialog | reply + fallback | eval set |
| analogs | build: classify+tag `output.csv`; runtime: category+tags → aggregate band | CSV; classification | price/days band | build report; lookup tests |
| estimator | classify (+tags) → analyse → architecture → effort; modes for clarification + caller | redacted ТЗ + mode flags | structured estimate (+ open Qs per mode) | eval + judge |
| pricing | hours → ₽/weeks via rules + analog band + mins | effort, band, config | price + timeline band | unit tests |
| proposal | КП render: Jinja HTML blank and/or plain text for table row | estimate + pricing + format | HTML and/or plain text | no analog text; format matches mode |
| api | chat, estimate (SSE), health, Bitrix hook | HTTP | JSON / SSE / HTML | TestClient |
| notify | «новая заявка #ID» only | Bitrix event | messenger msg | fake event test |
| parser | S4: pull orders/sources on schedule; brief estimate call | external source (TBD) | ТЗ text → estimator | scheduled run; no PD leak |

Details → `agent_docs/plans/system_design.md`.

## 5. Libraries

| Library | Purpose | Stage | Status |
|---|---|---|---|
| fastapi, uvicorn[standard] | HTTP API | S0 | pending ✅ |
| pydantic, pydantic-settings | schemas, settings | S0 | pending ✅ |
| pyyaml | config YAML | S0 | pending ✅ |
| openai | OpenAI-compatible transport | S0 | pending ✅ |
| httpx | Serper, Telegram, Bitrix | S0 | pending ✅ |
| jinja2 | КП templates | S2 | pending ✅ |
| pytest, pytest-asyncio, respx (dev) | tests, HTTP mocks | S0 | pending ✅ |
| ruff, mypy, bandit, types-PyYAML (dev) | gates | S0 | pending ✅ |
| google-genai / Yandex SDK / weasyprint | only if needed later | S1–S2 | via @Planner |
| parser / scheduler libs | S4 only | S4 | via @Planner — **not** installed now |

## 6. Folders and rule packs

Layout (D-001): root = backend repo; `ai_landing/` gitignored here.

| Module | Working folders | Rule action |
|---|---|---|
| backend modules | `src/<module>/`, `config/`, `tests/…` | keep `backend-python/*`; refresh `paths-access` Project folders + `tooling` tables |
| llm prompts | `src/llm/prompts/` | keep `llm-wrapper-design.mdc` (adapt task names in draft note) |
| proposal templates | `src/proposal/templates/` | keep `frontend-jinja2/*` for this path only |
| analogs / eval / site check | `dev/*`, `data/analogs/`, `data/eval/` | backend-python |
| content | `content/cases/`, `content/faq/` | new `landing-site.mdc` |
| landing | `ai_landing/` | new `landing-site.mdc` + skill `package-landing-case` |
| PD / secrets / analogs secrecy | cross-cutting | new `pd-boundary.mdc` |
| deploy | `Dockerfile`, `compose.yaml`, `Caddyfile`, `scripts/deploy/` | tooling + S3 instructions |
| parser (S4) | `src/parser/` (when planned) | paths-access row at S4; no bootstrap change now |

Do **not** rewrite the whole rule framework. Process/invariant rules stay. New/updated drafts → `agent_docs/drafts/cursor_rules/`.

## 7. Decisions log

- D-001 Root = backend repo; `ai_landing/` gitignored → own repo later. Why: `.cursor` paths address root `src/` / `agent_docs/`. Rejected: sibling `ai_offer_agent/` (path rewrites).
- D-002 No RU server. PD collection only in Bitrix24 `.ru`.
- D-003 Lead = native Bitrix24 CRM form; no webhook URL in frontend; bot shows «Оставить заявку» + owner contacts only.
- D-004 PD: warning + JS redaction + server `guard`; no raw user text stored; IP = daily-salted hash in memory.
- D-005 No CrewAI; explicit `llm` pipeline. Seeds from `/work/ai_price_count`.
- D-006 LLM → effort hours; code → price/timeline bands. LLM never emits final ₽. Modes (D-020) do not change this.
- D-007 `docs/output.csv` + analog index out of git and out of landing; prompts/КП get aggregates only. **UX / КП copy must never disclose** fl.ru, the order database, or that bands come from scraped bids — internal kitchen only; client sees a primary estimate grounded in experience, not the source. `.gitignore` must cover `docs/` (or at least `docs/output.csv`) — currently only `.dockerignore` excludes `docs/`.
- D-008 `content/` SSOT for landing pages and KB; MVP KB = section pick into prompt, no vector DB.
- D-009 Limits: 20 chat + 1 estimate / IP-hash / day; key spend cap; exhaustion → owner contacts.
- D-010 Search: Serper + provider-native where available; capped per estimate.
- D-011 КП = Jinja2 HTML + print CSS (primary site path); plain-text output is an additional shape under D-020.
- D-012 Stateless backend, no DB in MVP; limits in memory (single worker).
- D-013 Notify: Bitrix event → backend → messenger with lead ID only; fallback Bitrix email.
- D-014 Static HTML/CSS/vanilla JS; Metrica with webvisor masking of chat/form fields.
- D-015 Docker + Caddy on existing EU demo host; landing domain in S3; API hostname under that domain.
- D-016 Russian only in MVP.
- D-017 Analog similarity = **category + tags**, not vectors. Main categories (from ai_price taxonomy: text / vision / assistants / voice / …) plus a tag vocabulary (e.g. automation, crm, bitrix, voice_bot, rag, text_matching). LLM proposes tags for a ТЗ and for each analog at index build; lookup intersects category then tags. Tag list frozen in `config/` and refined in S2.
- D-018 Content sync MVP: author in `content/`; generate/update `ai_landing/` from it; backend KB reads `content/` on start (or file watch). **Do not** scrape the public site in MVP (fragile HTML, mixed content). Later, when `ai_landing` is a separate repo: CI publish from `content/` (preferred) or webhook «content changed → reload KB». Scraping remains a last resort.
- D-019 **Parser in monolith (S4 ticket).** Order/source parser is another module of the same backend service, scheduled ~every 15 minutes (low load assumed). Feeds redacted ТЗ into the estimator in a brief mode. Rejected for this horizon: separate microservice / separate deployable. Scheduler tech and source adapters deferred to S4 planning; no parser libraries in MVP install.
- D-020 **Estimator modes (design in S2).** Two orthogonal axes so S4 reuses the pipeline without rewrite: (1) `clarification_policy` — `ask_now` vs `defer_in_kp`; (2) `output_format` — `html_blank` vs `plain_text`. **Defaults live in config** (site default = `ask_now` + `html_blank`); HTTP API exposes these as **separate request fields/flags**, not a single preset enum only (callers may omit → config defaults). Parser (S4) typically sends `defer_in_kp` + `plain_text` (no SSE). Pricing stays deterministic (D-006).
- D-021 **Clarification round cap + after-cap UX.** Max clarification rounds from config (site demo default **1**). After the cap, remaining gaps go into `open_questions[]` / КП («надо будет прояснить»), and the pipeline **still** produces the primary estimate and price/timeline bands (internally grounded in analog history; D-007 — never tell the client about the order base). КП / widget also CTA to the Bitrix24 form for a detailed case review — primary estimate is not empty chat fluff.

## 8. Risks and open points

- S0: Python/uv layout; first providers; native-search spike; Bitrix free-plan CRM form + events; Metrica masking; policy/consent texts (owner); which demos to show (http/IP); landing page structure.
- S1: FAQ question set + thresholds (owner); widget history; injection refusals.
- S2: tag vocabulary + labeling remaining analog rows; clean bid outliers; rate card / minimums (owner); search cap; КП sections; wire D-020 flags + config defaults + D-021 round cap / Bitrix CTA copy; both output formats so S4 need not rewrite.
- S3: domain, Caddy, CORS, how analog index is copied to the server, limit reset on restart; owner legal checklist (RKN, policy, consent).
- S4 (ticket only): which order sources; auth/secrets; schedule runner; where brief КП/`plain_text` is written; rate limits for non-browser callers; PD redaction on scraped/source text.
- Sync after split repos: concrete CI/webhook in S3 planning.
- Legal residual (not legal advice): IP hashes on EU server; Metrica; US provider ToS → switch via registry.
