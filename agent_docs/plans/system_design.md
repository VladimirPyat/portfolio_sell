# System design

Status: DRAFT (Architect v1.1, 2026-10-28). Frame → `agent_docs/plans/masterplan.md` (APPROVED v1.1). Field-level shapes are indicative; @Planner refines per stage.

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
  G --> E[estimator] --> P[pricing] --> PR[proposal<br/>Jinja2 HTML]
  P --> AN[analogs index<br/>category + tags → aggregates]
  AS & E --> LLM[llm<br/>provider registry, search]
  F -- PD --> B[(Bitrix24 CRM, RU)]
  B -- lead ID event --> A --> N[notify<br/>lead ID only] --> T[Messenger]
  C[content/ SSOT] --> L
  C --> KB
```

PD boundary: names/phones/emails exist only in the Bitrix24 form and CRM. The widget and `guard` redact chat/ТЗ text; the backend stores no raw user text, logs metadata only, keeps IP only as a daily-salted hash in memory. The analog base never leaves the backend except as numeric bands.

Content sync (D-018): `content/` is the single source. Landing pages are generated or hand-synced from it; KB loads it at process start. No public-site scrape in MVP.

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
- Open: native search per provider (S0 spike).

### guard
- Purpose: same redaction as the widget; length caps; per-IP-hash daily counters (chat 20, estimate 1).
- Inputs: raw text, client IP (trusted proxy header).
- Outputs: `{text_redacted, redactions[]}` or reject code.
- Success: shared `tests/fixtures/pd_vectors.json` pass in Python and in the widget check (S0/S1).
- Open: in-memory counters reset on restart (accepted for MVP).

### content
- Purpose: business-oriented case cards and FAQ in markdown; SSOT for landing and KB (D-008, D-018).
- Shapes: case `{slug, title, business_problem, solution, effect, metrics_public[], demo_url?, tags[], status}`; FAQ `{id, question_variants[], answer, links[]}`.
- Inputs: portfolio cases (RO `/work/portfolio`), owner answers.
- Success: every number traceable to portfolio or owner.
- Open: FAQ list (owner, S0–S1); reviews/awards later.

### landing (`ai_landing/`)
- Purpose: static pages (offer, services, cases, «демо за вечер», FAQ, contacts, policy, consent), chat widget, Bitrix24 CRM form, Metrica.
- Widget: PD warning, JS redaction, redaction notice, redacted history in sessionStorage, limits/fallback UI, «Оставить заявку» → CRM form, ТЗ mode with SSE status + КП.
- Inputs: `content/`, API base URL constant.
- Success: site check (no secrets/webhook URLs, no CDN frameworks); HITL.
- Open: design (S0); demos on raw IP/http.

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
- Purpose: classify (category + tags or exclusion) → analyse (risks, questions; optional search) → architecture → effort breakdown. Non-target → fixed rejection text.
- Outputs: `{category, tags[], risks[], questions[], stages[{name, description, complexity, hours_min, hours_max}], assumptions[]}`.
- Success: classifier vs labeled set; judge on sample ТЗ.
- Open: step merge vs quality; search cap.

### pricing
- Purpose: deterministic rules: hours → cost via rate config, coefficients, minimal price/term, blended with analog band.
- Inputs: effort, analog band, `config/pricing/*.yaml`.
- Outputs: `{price_min, price_max, weeks_min, weeks_max, basis[]}`.
- Success: unit tests. Open: rule set (owner, S2).

### proposal
- Purpose: Jinja2 HTML + print CSS; disclaimer «не является офертой».
- Success: render tests; no analog text; HTML-escaped user-derived fields.

### api
- Purpose: FastAPI: chat, estimate (SSE then КП), health, Bitrix event hook; CORS = landing origin only.
- Success: TestClient for limits, redaction, rejection.

### notify
- Purpose: Bitrix lead event (shared secret) → «новая заявка #ID».
- Open: free-plan outgoing events (S0 check); fallback Bitrix email.

### Content sync (ops)
- MVP: edit `content/` → regenerate landing pages (skill / script) → restart or reload KB.
- After `ai_landing` split: CI copies/builds from `content/` (preferred) or webhook to reload KB. Scraping the public site is out of MVP (D-018).

### dev tools
- `dev/analogs_build` — index build with classify+tag. `dev/eval` — classifier, judge, assistant set. `dev/site_check` — landing validator (stdlib). `dev/landing_build` (optional) — markdown → static pages.
