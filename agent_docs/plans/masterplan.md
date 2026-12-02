# Masterplan — AI development marketing site + offer agent

- Version: v1.5 · Status: APPROVED (amended) · Date: 2026-11-28
- Changelog:
  - v1 … v1.2.1 — landing + EU FAQ/estimator frame; D-001, D-017…D-021.
  - v1.3…v1.3.1 — own lead form on RU hosting (D-022…D-028); `ai_landing/` tracked; S0.3.
  - v1.4 — KB-miss log D-004 (30 d); D-009/D-012/D-025/D-029; S1 FAQ assistant.
  - v1.5 — MVP fast launch: real in-repo estimator/КП deferred (external KP); mock `POST /estimate` behind Caddy path split; chat = this service; drop `form_sent`; public `api.agents-lab.ru`; temporary browser→EU CORS; S2 superseded / S3 exit without real КП; S4 → external KP. Supersedes obsolete draft `drafts/masterplan_v1_5_delta.md` (S2a split).

## 1. Goal

Marketing site for custom AI development (portfolio cases), with an FAQ assistant and a stable public estimate path. Spec: `docs/marketing_site_specs.md`. Analog CSV remains internal (`docs/output.csv`, gitignored) for a **future / external** KP project — not MVP exit here.

- MVP: landing (cases, offer, FAQ, contacts, draft policy/consent, lead form → Yandex Mail, Metrica) + FAQ `/chat` + **mock** `POST /estimate` (stable contract) + deploy (RU site live; EU `api.agents-lab.ru`). Russian only. Stages S0, S0.3, S1, **S3a**, S3.
- Out of this repo’s MVP: full ТЗ→КП estimator (analogs, pricing, proposal, judge). Spun out / external KP; may reopen later.
- Next (S4): order/source **parser** calling **external KP** (service auth later), not in-process estimator in this monolith.
- Later: assistant eval; CRM sink; English; uploads; server PDF; RU chat proxy / tighter API auth; optional vector KB.

## 2. Spec clarifications

| Question | Answer | Decision |
|---|---|---|
| Lead capture | Own form on landing origin → RU handler → owner email; EU never gets contacts | D-022, D-023, D-027 |
| Lead fields / SMTP spool | Phone + any of email/Telegram/MAX; spool outside webroot | D-026 |
| Env vs config | Env = secrets + `APP_ENV`; tunables in tracked profiles | D-028 |
| PD in chat | Warn + JS + server redaction; redacted KB-miss only (30 d); no `form_sent` | D-004, D-031, D-029 |
| Public API host | `api.agents-lab.ru` (DNS A → EU VPS); site `https://www.agents-lab.ru/` | D-025, D-030 |
| Chat vs estimate | Caddy path split: `/chat*` → this chat service; `/estimate*` → mock now, external KP later | D-030 |
| Estimate in MVP | Request mode `mock` → canned JSON; no LLM/SSE required | D-030, L-16…L-18 |
| Chat access (temp) | Browser → EU `/chat` directly; CORS/`site_origin` = `https://www.agents-lab.ru` | D-032 |
| Limits | 20 chat / IP-day; estimate limit reserved for real KP; 3 leads/day on RU | D-009, D-026 |
| Price / analogs / modes | Deferred with estimator spin-out (external KP / reopen) | D-006†, D-017†, D-020†, D-021† |
| Bot fallback | Unknown / limit → `/lead.html` (sessionStorage prefill ok); no EU callback after submit | D-009, D-031 |
| Hosting / repos | Landing + lead on sweb (or RU VPS); one repo; `content/` SSOT | D-001, D-018, D-022 |
| Post-MVP parser | Separate stage; feeds **external KP**, not in-monolith estimator | D-019 amended |

† Suspended for this repo’s MVP exit; history kept; apply in external KP / reopen.

## 3. Stages

| Id | Goal | Modules | Exit criterion | Verify |
|---|---|---|---|---|
| S0 | Backend foundation + landing MVP (done) | core, llm, guard, content, landing | check.sh; live smoke; site check | offline + live + HITL |
| S0.3 | RU site + lead → Yandex (done) | landing, lead_form, content, core | HTTPS; test lead; no PD in logs | probe + offline + live-mail + HITL |
| S1 | FAQ `/chat` + widget + KB-miss log + D-029 copy (done) | core, guard, llm, kb, assistant, api, content, landing | offline + live scenarios + HITL | offline + live + HITL |
| S2 | In-repo ТЗ→КП estimator | — | **Deferred / SUPERSEDED for this repo MVP** (external KP / reopen). S2a/S2a_v2 plans = historical. | — |
| **S3a** | Thin launch: merge `fix/cr001-llm-api`; drop `form_sent`; mock estimate upstream + Caddy `/chat*` vs `/estimate*`; widget `apiBase` → `https://api.agents-lab.ru`; CORS www; deploy smoke | api, deploy, landing, (mock estimate process) | Prod chat works; mock estimate canned; no `form_sent`; CORS/DNS/TLS ok | offline + prod smoke + HITL |
| S3 | Soft launch wrap: prune cron; owner legal checklist (draft/noindex ok if owner accepts) | api, deploy, landing, lead_form | Chat + mock estimate + lead→email on prod; legal done or consciously deferred | prod smoke checklist |
| S4 | Parser → **external KP** (service auth later) | parser, api/core (+ external KP) | Scheduled pull; estimates via external KP sink | offline + scheduled smoke |

S0.3 probe rule unchanged (fail → RU VPS, D-022). Keep branch `refactor/estimator-rewrite` unmerged. Extended assistant eval = later.

## 4. Modules

| Module | What it does | Input | Output | Success check |
|---|---|---|---|---|
| core | settings: env + `config/app.yaml`; metadata-only logging | env, `config/` | typed settings | fail fast |
| llm | OpenAI-compat client, registry, prompts, search | task, messages | text / structured | live smoke |
| guard | PD redaction, caps, IP-hash limits | text, IP | redacted or reject | PD vectors |
| content | cases, FAQ, site blurbs; SSOT | portfolio (RO), owner | `content/**` | feeds landing + KB |
| landing | static site, widget, lead form, Metrica | `content/`, API URL | `ai_landing/` | site check + HITL |
| lead_form | RU handler → email + spool | form POST | email; `{ok, lead_id}` | offline + live-mail |
| kb | load `content/`, pick entries | `content/` | KB context | scenario hit |
| assistant | FAQ from KB; miss → lead CTA + miss log; no PD asks | redacted msg + session | reply + action | live scenarios |
| analogs / estimator / pricing / proposal | **Deferred / out of MVP** (code may exist on branches) | — | — | external KP / reopen |
| api | `/chat`, `/health`; **no** lead routes; **no** required `form_sent`; estimate **not** in chat process (Caddy → mock/KP) | HTTP | JSON | TestClient |
| mock_estimate | Thin separate process/port: canned `POST /estimate` (`mode: mock`) | HTTP | canned JSON | smoke; disable without chat redeploy |
| notify | deferred lead-ID ping | lead event | messenger | fake event |
| parser | S4: schedule → external KP (service auth later) | external source | ТЗ → external KP | scheduled; no PD leak |

Details → `agent_docs/plans/system_design.md` (Planner refines after S3a).

## 5. Libraries

| Library | Purpose | Stage | Status |
|---|---|---|---|
| fastapi, uvicorn, pydantic, pydantic-settings, pyyaml, openai, httpx | API, LLM | S0 | installed |
| pytest, pytest-asyncio, respx, ruff, mypy, bandit, types-PyYAML | gates | S0 | installed |
| jinja2 | КП HTML | real KP / reopen | **not required for mock launch** |
| lead_form: stdlib only | hosting | S0.3 | n/a |

## 6. Folders and rule packs

Layout unchanged (D-001): one repo; `ai_landing/` tracked; secrets ignored. Mock estimate lives **outside** the chat package (Planner places under e.g. `scripts/` or a small service dir — chat must not own KP logic).

| Area | Folders | Rule action |
|---|---|---|
| chat backend | `src/{core,llm,guard,kb,assistant,api}/` | backend-python; paths-access + tooling |
| deferred KP modules | `src/{analogs,estimator,pricing,proposal}/` — not launch scope | — |
| content + landing | `content/**`, `ai_landing/` | landing-site + skill |
| lead_form | `deploy/sweb/` | stdlib / backend gates |
| deploy | EU Caddy path split; RU `deploy/sweb/` | tooling draft note for Planner |
| PD / secrets | cross-cutting | pd-boundary draft: drop `form_sent` path (D-031) |

Rule drafts → `agent_docs/drafts/cursor_rules/` (human copies into `.cursor/`).

## 7. Decisions log

- D-001 … D-003 / D-013 / D-015 — as in v1.3–v1.4 (Bitrix/GitVerse era superseded by D-022…D-025).
- D-004 PD + redacted KB-miss log (30 d). *Amended v1.5 (D-031):* no `form_sent` marker / EU callback after lead submit; miss JSONL = redacted question + metadata only.
- D-005 No CrewAI; explicit `llm` pipeline.
- D-006 Effort→price in code. **Deferred for this repo MVP** (external KP).
- D-007 Analog CSV secrecy (still binds any future KP).
- D-008 / D-018 `content/` SSOT; no scrape.
- D-009 Chat 20/day; CTA = lead form. Estimate daily cap applies when real KP is wired.
- D-010 Search adapters (chat/eval as needed; estimate search with real KP).
- D-011 КП Jinja HTML — with real KP / reopen (not mock launch).
- D-012 No DB; in-memory sessions + limits + miss registry; single worker.
- D-014 Static site; Metrica masks chat/form.
- D-016 Russian only in MVP.
- D-017 Tag analogs. **Deferred for this repo MVP.**
- D-019 *Amended v1.5:* S4 parser is a ticket on **this** chat-oriented service only as far as pulling sources; it calls **external KP** (service auth later). Rejected for MVP: in-process estimator in this monolith; microservice-for-chat unchanged.
- D-020 / D-021 Estimator modes / round cap. **Deferred for this repo MVP.**
- D-022 … D-028 — lead on RU, env/config split, hosting (unchanged substance). *D-025:* public API host `api.agents-lab.ru`.
- D-029 Chat data-flow disclosure (policy + widget); legal checklist may stay draft/noindex until owner re-reads whole KB (L-23).
- **D-030** Path split on one public EU host: `/chat*` → this repo’s chat service; `/estimate*` → mock process now, real KP service later; stable paths so the widget need not rewire. Mock = separate port/upstream from chat.
- **D-031** Drop `POST /chat/miss/{id}/form_sent` from MVP; lead success stats on RU only; sessionStorage prefill of redacted question on `/lead.html` may remain; KB-miss redacted log kept (D-004).
- **D-032** Temporary browser→EU chat with CORS/`site_origin` = `https://www.agents-lab.ru`; post-launch may add RU reverse-proxy / service token; parser/KP non-browser auth is separate and not solved by CORS.

Do **not** treat old draft ids D-030…D-034 from `drafts/masterplan_v1_5_delta.md` (S2a smeta) as current MVP law.

## 8. Risks and open points

- Temporary CORS-only API abuse surface → revisit proxy/token after launch (D-032 / L-14).
- DNS + TLS for `api.agents-lab.ru`; single worker; prune cron; retire other demos on the same VPS over time.
- Exact `/estimate` JSON schema → @Planner (frame: `mode: "mock"` → canned; streaming/`pending`/`rejected` later additive).
- Legal draft/noindex until full KB read (`drafts/legal_review.md`); S3 may go live on tech/draft terms per owner.
- T-S1-01 design path (content→KB; optional `dev/landing_build/` for `faq.html`); site pages may stay hand-uploaded. T-S1-02 verify in HITL; T-S1-03 nice-to-have; T-S1-04…06 post-launch.
- GH Actions content→EU KB deploy → later, not blocking frame.
- Mock process location / how to disable → Planner in S3a.
- Rule draft updates (pd-boundary no `form_sent`; tooling Caddy path split) → Planner/Architect drafts under `drafts/cursor_rules/`.
