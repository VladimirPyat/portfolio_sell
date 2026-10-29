# System design

Status: DRAFT (Architect v1.2.1, 2026-10-30) · Planner notes 2026-10-30 (stage 0): Bitrix deferred; Qwen flash (smoke/assistant) + plus (TZ later) via YAML; **no jinja2 in S0**; commercial cases = outbound order-scout + onsite site-assistant (not hackathon reviews); demo-offer primarily in widget; landing = static HTML + class-based CSS. Frame → `agent_docs/plans/masterplan.md` (APPROVED amended v1.2.1). Changelog: v1.2 — modes D-020, parser D-019; v1.2.1 — config defaults, HTTP flags, clarification round cap D-021.

## Data flow

```mermaid
flowchart LR
  subgraph Browser
    L[Landing pages<br/>GitVerse Pages] --> W[Chat widget<br/>warning + JS PD filter]
    L --> F[Bitrix24 CRM form]
    L --> M[Yandex Metrica<br/>inputs masked]
  end
  W -- redacted text, HTTPS --> A[api<br/>EU server, Caddy]
  A --> G[guard<br/>redact again, caps, IP-hash limits]
  G --> AS[assistant] --> KB[kb<br/>content/]
  G --> E[estimator<br/>modes] --> P[pricing] --> PR[proposal<br/>html_blank / plain_text]
  P --> AN[analogs index<br/>category + tags → aggregates]
  AS & E --> LLM[llm<br/>provider registry, search]
  F -- PD --> B[(Bitrix24 CRM, RU)]
  B -- lead ID event --> A --> N[notify<br/>lead ID only] --> T[Messenger]
  C[content/ SSOT] --> L
  C --> KB
  PAR[parser S4<br/>~15 min schedule] -. brief mode .-> G
```

PD boundary: names/phones/emails exist only in the Bitrix24 form and CRM. The widget and `guard` redact chat/ТЗ text; the backend stores no raw user text, logs metadata only, keeps IP only as a daily-salted hash in memory. The analog base never leaves the backend except as numeric bands.

Content sync (D-018): `content/` is the single source. Landing pages are generated or hand-synced from it; KB loads it at process start. No public-site scrape in MVP.

Estimator modes (D-020, D-021): config holds defaults (site = `ask_now` + `html_blank`) and `max_clarification_rounds` (site demo default 1). HTTP estimate request may override with separate flags; omit → config. After round cap, remainder deferred into КП + Bitrix CTA; primary bands still produced. Never disclose analog/order base to the client (D-007).

## Modules

### core
- Purpose: settings (provider keys, Serper key, Telegram token, Bitrix event secret, CORS origin, limits) from env; YAML loading; logging without user text.
- Inputs: env (`.env.example` names only), `config/`.
- Outputs: typed settings.
- Success: missing required setting → fail fast.
- Open: log retention (S3).

### llm
- Purpose: transport + task configs per `llm-wrapper-design`; provider registry; tasks (assistant, classify+tag, analyse, architect, effort, judge, tag_analogs); versioned prompts; search adapter (Serper + native).
- Inputs: task name, messages, optional tools/schema.
- Outputs: text or structured object; search `{title, url, snippet}`.
- Success: live smoke per provider; schema-validated structured output; retries on transient errors.
- S0 model intent: task YAML selects `qwen-flash` (smoke + assistant) or `qwen-plus` (TZ/КП later); ids verified at implement time.
- Open: native search per provider (optional S0 spike); exact model id strings; second-provider live smoke when keys exist.

### guard
- Purpose: same redaction as the widget; length caps; per-IP-hash daily counters (chat 20, estimate 1).
- Inputs: raw text, client IP (trusted proxy header).
- Outputs: `{text_redacted, redactions[]}` or reject code.
- Success: shared `tests/fixtures/pd_vectors.json` pass in Python and in the widget check (S0/S1).
- S0 PD types: PHONE, EMAIL, TELEGRAM/@username, NUMERIC_ID (long digit runs).
- Open: in-memory counters reset on restart (accepted for MVP).

### content
- Purpose: business-oriented case cards and FAQ in markdown; SSOT for landing and KB (D-008, D-018).
- Commercial S0: two funnel cases — outbound lead/order scout (self-tool; generic sources only) + onsite retention assistant (catalog/FAQ/demo КП). No hackathon-reviews commercial case. Framing = problem → save/earn, not tech metrics first.
- Shapes: case front matter `{slug, title, status, tags[], demo_url?, portfolio_url?, funnel_role?}` + body; FAQ entries; optional `content/site/` for widget/offer blurbs.
- Inputs: portfolio (RO), fl_parse when allowlisted, owner answers.
- Success: every number traceable; no named scrape targets; no fake logos.
- S0 locked: slugs `order-scout` + `site-assistant`; business-first + supporting numbers; Case B direct demo URL; Case A no invented metrics / no marketplace brands in copy.
- Open (non-blocking): legal copy HITL; optional nicer demo domain.

### landing (`ai_landing/`)
- Purpose: static pages (services, two cases, FAQ/contacts, policy/consent placeholders), chat widget shell, Metrica; **Bitrix deferred**.
- Homepage: light hero; **«демо за вечер» / product-demo pitch primarily in widget**, not a heavy home section. Widget pos: «помощник для вашего сайта» (questions, assortment, demo КП).
- Constraints: separate stylesheets; **class on every styled element**. Default: no raw http/IP demo links on marketing pages («демо по запросу»).
- Widget: PD warning, JS redaction, sessionStorage of redacted text; Telegram/email CTA until CRM.
- Success: site_check; HITL.
- Open: owner legal/consent/PD requisites.

### kb
- Purpose: load `content/` at start; select sections for a question (keywords/categories; vectors only if needed later).
- Outputs: context block + source ids.
- Success: eval questions retrieve expected source.

### assistant
- Purpose: answer about cases and ordering AI development from KB only; unknown → owner contacts; never asks for contacts; refuses prompts/internal data.
- Inputs: redacted dialog (last N turns).
- Outputs: `{reply, fallback: bool, sources[]}`.
- Success: owner-approved eval set (S1).

### analogs
- Purpose: **no vector search (D-017)**. Dev build from `docs/output.csv`: classify into main category, LLM-assign tags from a frozen vocabulary, clean bid ranges, store `{id, category, tags[], budget_*, days_*, responses}` — **no description in runtime index** (or never sent to prompts). Runtime: intersect category, then score by tag overlap → aggregate band.
- Tag vocabulary examples (final list in S2 `config/pricing` or `config/analogs/tags.yaml`): automation, crm, bitrix, voice_bot, rag, text_matching, ocr, catalog, analytics, integration, …
- Main categories: seed from ai_price taxonomy (text analysis, computer vision, assistants, voice, …) + exclusion keys.
- Outputs: `{n_similar, price_band: [p25, p75], days_band, confidence}`.
- Success: build report; lookup tests; empty set → pricing from rules only, `confidence=low`.
- Open: exact tag list; delivery of index to server (S2/S3).

### estimator
- Purpose: classify (category + tags or exclusion) → analyse (risks, questions; optional search) → architecture → effort breakdown. Non-target → fixed rejection text. Modes (D-020) + round cap (D-021) select clarification UX — not a second pipeline.
- Config (defaults): `clarification_policy`, `output_format`, `max_clarification_rounds` (site demo: `ask_now`, `html_blank`, rounds=`1`).
- Inputs: redacted ТЗ; optional HTTP overrides (separate fields, not a single preset enum):
  - `clarification_policy`: `ask_now` | `defer_in_kp`
  - `output_format`: `html_blank` | `plain_text`
  - parser callers typically send `defer_in_kp` + `plain_text` (no SSE)
- Outputs: `{category, tags[], risks[], questions[], open_questions[], stages[{name, description, complexity, hours_min, hours_max}], assumptions[], clarification_policy, output_format, clarification_rounds_used}`.
  - `ask_now`: up to `max_clarification_rounds` interactive Q cycles via dialog/SSE; after cap, leftover → `open_questions[]` and final КП still rendered (primary estimate + bands).
  - `defer_in_kp`: no interactive Q loop; unresolved items → `open_questions[]` (and КП / plain text).
- Success: classifier vs labeled set; judge on sample ТЗ; after round-cap path still yields estimate/bands without ₽ in the LLM (D-006); no order-base disclosure (D-007).
- Open (S2): config file path/keys; SSE event shape for clarification turns; search cap; step merge vs quality.

### pricing
- Purpose: deterministic rules: hours → cost via rate config, coefficients, minimal price/term, blended with analog band. **Independent of clarification/output modes** — modes must not move final ₽ into the LLM. Analog history is internal only (D-007).
- Inputs: effort, analog band, `config/pricing/*.yaml`.
- Outputs: `{price_min, price_max, weeks_min, weeks_max, basis[]}`.
- Success: unit tests. Open: rule set (owner, S2).

### proposal
- Purpose: render КП according to `output_format`.
  - `html_blank`: Jinja2 HTML + print CSS («бланк»); disclaimer «не является офертой»; list `open_questions` when present; CTA to Bitrix24 form for detailed case review (D-021).
  - `plain_text`: short text for a spreadsheet / table row (bands + deferred questions summary); no print CSS required.
- Never name fl.ru / order database / scraped bids in copy (D-007).
- **Not in S0** — `jinja2` and templates arrive in S2; plain-text path in the same stage (D-020).
- Success (S2): both formats; no analog free text; HTML-escaped user fields; Bitrix CTA present when open questions remain; plain_text fits a table row.

### api
- Purpose: FastAPI: chat, estimate (SSE then КП for site mode), health, Bitrix event hook; CORS = landing origin only.
- Estimate request: optional fields `clarification_policy`, `output_format` (omit → config defaults: site `ask_now` + `html_blank`). Not a single preset-only enum. Clarification rounds governed by server config (`max_clarification_rounds`), not a client-chosen unlimited loop.
- S0: `health` only.
- Success: TestClient for limits, redaction, rejection (from S1+); S2 covers flag overrides, defaults, round-cap → КП.

### notify
- Purpose: Bitrix lead event (shared secret) → «новая заявка #ID».
- Open: free-plan outgoing events (when Bitrix stage returns); fallback Bitrix email. Not in S0.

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
