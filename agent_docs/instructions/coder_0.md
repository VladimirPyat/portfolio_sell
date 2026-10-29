# Coder instructions — Stage 0

**Role:** @Coder  
**Plan:** `agent_docs/plans/stage_0.md` (LOCKED)  
**Contracts:** `content.md`, `guard.md`, `llm_layer.md`, `http_api.md`  
**Rules:** `tooling.mdc`, `paths-access.mdc`, `landing-site.mdc`, `pd-boundary.mdc`, `llm-wrapper-design.mdc`, `command-execution.mdc`  
**Skill (cases):** `.cursor/skills/package-landing-case/SKILL.md` (scratch under `agent_docs/drafts/landing-work/` → trash after success)

**Run Mode:** Prefer temporary **Auto-review** for `uv sync` / first lockfile create and for live Qwen smoke; switch back after `TEST_PASS`. Default allowlist+sandbox for offline work.

Do **not** implement Bitrix, jinja2, chat/estimate routes, KB, notify, or invent Case A marketplace brands / metrics.

---

## Acceptance criteria

1. `pyproject.toml` + `uv.lock` exist; `uv sync --locked` works; deps exactly as approved (no `jinja2`).
2. `scripts/dev/{env,test,test_live,lint,typecheck,check,run}.sh` present; `source scripts/dev/env.sh` then `scripts/dev/check.sh` green offline.
3. Packages importable: `core`, `llm`, `guard`, `api` under `src/` (`--app-dir src`).
4. Settings fail fast on missing required env when smoke/provider selected; `.env.example` lists key **names** only (extend comments for later Serper/Telegram/Bitrix empty).
5. `config/llm/providers.yaml` + task YAML: Qwen models **flash** and **plus** (placeholder ids `qwen-flash` / `qwen-plus` until verified against provider docs — do not invent other ids); smoke task uses **flash**.
6. Live smoke: `scripts/dev/test_live.sh` (or pytest `tests/live` `-m live`) passes with `QWEN_API_KEY` for ≥1 call.
7. `guard` redacts `PHONE`, `EMAIL`, `TELEGRAM`/`@username`, `NUMERIC_ID` → `[TYPE_REDACTED]`; `tests/fixtures/pd_vectors.json` + unit tests pass.
8. Widget JS mirrors the same types/placeholders (shared vectors or mirrored fixture); PD warning visible.
9. FastAPI app: `GET /health` only; `scripts/dev/run.sh` starts uvicorn per tooling.
10. `content/cases/order-scout.md` + `content/cases/site-assistant.md` per stage_0 framing; FAQ/policy/consent shells; contacts fixed.
11. `ai_landing/` MVP pages per map below; **CSS split + class-based markup** (mandatory § Landing CSS).
12. `dev/site_check` exits 0: no secrets/webhook URLs, no CDN frameworks, flags inline `style=` / unclassed layout smells if feasible.
13. Manuals updated: `architecture.md` tree, `configuration_guide.md` (env + llm config), `quickstart.md` (sync/check/run/site); `manual_testing.md` S0 checklist without Bitrix test-lead (deferred).
14. `.gitignore` / `.cursorindexingignore` cover `.venv/`, `.cache/`, `ai_landing/` (already), `data/*` as in paths-access — do not weaken secret ignores.

---

## Target tree (create as needed)

```text
pyproject.toml
uv.lock
.env.example
src/core/          # settings, yaml load, logging
src/llm/           # client, registry, prompts/
src/llm/prompts/
src/guard/
src/api/           # main:app, health
config/llm/        # providers.yaml, task YAMLs (smoke_chat, …)
content/cases/order-scout.md
content/cases/site-assistant.md
content/faq/       # stub(s)
content/site/      # contacts, widget blurb, offer hints (NEW — see drafts/paths-access)
ai_landing/
  index.html
  cases/index.html
  cases/order-scout.html
  cases/site-assistant.html
  faq.html
  policy.html
  consent.html
  css/base.css          # reset/tokens
  css/layout.css
  css/components.css
  css/pages/home.css
  css/pages/case.css
  css/pages/faq.css     # as needed
  js/widget.js          # PD warning + redact + shell UI
  js/pd_redact.js       # shared patterns (or single module)
dev/site_check/
scripts/dev/*.sh
tests/unit/…
tests/live/…
tests/fixtures/pd_vectors.json
```

`ai_landing/` is gitignored — still create and validate locally; content SSOT stays tracked.

---

## Dependencies (approved — run once)

```bash
source scripts/dev/env.sh
# Create project + lock (needs network / permissions per tooling.mdc item 5):
uv init --name portfolio_sell   # only if no pyproject yet; or write pyproject by hand
uv add fastapi 'uvicorn[standard]' pydantic pydantic-settings pyyaml openai httpx
uv add --dev pytest pytest-asyncio respx ruff mypy bandit types-PyYAML
uv sync --locked
```

Configure `pyproject.toml`: `src` layout / package discovery; pytest `cache_dir=.cache/pytest`, marker `live` registered and deselected by default; ruff/mypy/bandit cache dirs under `.cache/` per tooling.

**Forbidden:** `jinja2`, pip/poetry, `uv lock --upgrade` without ask, CDN JS/CSS frameworks, external web fonts without ✅.

---

## Ordered steps

### A. Tooling skeleton
1. `pyproject.toml` + lock + sync (above).
2. Implement `scripts/dev/env.sh` (TMPDIR/caches under `.cache/`) and wrappers matching tooling tables.
3. Minimal packages so imports and `check.sh` can run.

### B. `core`
1. Settings via pydantic-settings from env; YAML loader for `config/`.
2. Logging without user message bodies.
3. Fail fast if selected provider key missing when creating LLM engine.

### C. `llm`
1. `providers.yaml`: `qwen` → `base_url`, default model, `api_key_env: QWEN_API_KEY`.
2. Register model ids flash + plus (verify strings; placeholders OK initially).
3. OpenAI-compatible client; retries; task factory by name.
4. Task `smoke_chat` → flash + versioned prompt under `src/llm/prompts/`.
5. Offline tests with mocked transport; live test under `tests/live/`.

### D. `guard` + PD fixtures
1. Implement redaction types per `contracts/guard.md`.
2. Author `tests/fixtures/pd_vectors.json` (input → expected).
3. Unit tests; export/mirror pattern list for widget JS (same placeholders).

### E. `api`
1. FastAPI `api.main:app`; `GET /health` JSON liveness only.
2. No chat/estimate/Bitrix routes in S0.

### F. `content/` (SSOT first)
1. Write case markdown per `stage_0.md` §3 and `contracts/content.md`.
2. Case A: no marketplace brands; no invented metrics; status self_tool.
3. Case B: business-first; supporting numbers subordinate; `demo_url: http://193.228.139.99/`.
4. FAQ stubs; `content/site/` contacts + widget blurb («помощник для вашего сайта», демо-КП / ассортимент / «демо за вечер» soft pitch for widget).
5. Policy/consent **placeholders** marked as draft / HITL.

### G. Landing (`ai_landing/`) — **CSS / classes HARD REQUIREMENT**

**Presentation must live in separate CSS files** so a designer can restyle without rewriting content HTML.

**Required CSS split (minimum):**

| File | Responsibility |
|---|---|
| `css/base.css` | Tokens (colors, spacing, fonts), reset/normalize — **no** page-specific layout |
| `css/layout.css` | Page shell: header/nav, main, footer, containers, grids |
| `css/components.css` | Reusable blocks: buttons, case-cards, tags, widget chrome, forms |
| `css/pages/home.css` | Home-only |
| `css/pages/case.css` | Case detail |
| `css/pages/*.css` | FAQ / legal as needed |

**Markup rules:**
- Every visual element addressed via **class** (BEM-like: `hero`, `hero__title`, `case-card`, `case-card__effect`, `widget`, `widget__warning`, …).
- **Forbidden:** inline `style="…"` on content/layout; styling via bare tag selectors for brand/layout (`section {…}`, `h1 {…}` as primary design hooks). Tag selectors only for minimal base reset in `base.css`.
- HTML links stylesheets explicitly; no bundler; no CDN frameworks; no external fonts without ✅.
- Deviation from `landing-site.mdc` «one CSS» line: **this stage requires multi-file CSS** (propose rule draft under `agent_docs/drafts/cursor_rules/` if not already).

**Pages / IA:**
1. `index.html` — nav, hero (light helper mention), services, two case cards, contacts, footer; **no** heavy «демо за вечер» section.
2. `cases/index.html`, `cases/order-scout.html`, `cases/site-assistant.html`.
3. `faq.html`, `policy.html`, `consent.html` (placeholders).
4. Contacts: `vpyatnitsky@yandex.ru`, `https://t.me/v_pyatnitsky` (optional GitVerse). CTA → Telegram/email (not Bitrix).
5. Case B: **direct** demo link `http://193.228.139.99/` (label that it is http/IP demo OK).
6. Widget shell: PD warning, redact-before-send, redaction notice, sessionStorage of redacted history, API base URL constant placeholder; copy for helper + demo-offer **in widget UI**.
7. Optional Metrica stub with input masking hooks (counter from portfolio `113766208` only if confirmed; else placeholder comment).

### H. `dev/site_check`
1. Stdlib checker: scan `ai_landing/` for secrets, Bitrix webhook URL patterns, CDN framework hints; prefer fail on widespread inline styles.
2. Runnable: `uv run --locked python -m dev.site_check`.

### I. Docs
1. Update `manuals/architecture.md` «Структура проекта» for new folders (`content/site/`, `ai_landing/css/…`, packages).
2. `configuration_guide.md` — env keys, llm YAML roles (flash vs plus).
3. `quickstart.md` — sync, check, run API, open landing statically, site_check.
4. Align `manual_testing.md` S0 with deferred Bitrix (see tester_0).

### J. Hand off
1. Run offline `scripts/dev/check.sh`.
2. Note live smoke needs key + network (Tester).
3. List HITL items for owner (legal texts, optional demo domain, optional Case A numbers).

---

## What NOT to do

- Add `jinja2` / `src/proposal/` templates.
- Bitrix form, webhooks, or CRM test lead.
- Chat / estimate / SSE / notify.
- Name scrape marketplaces (including any URL found under `/work/fl_parse`).
- Invent Case A percentages or client logos.
- Put keys or webhook URLs in `ai_landing/` or tracked YAML.
- Single monolithic CSS or inline-styled portfolio copy-paste.
- Read `.env` into chat/logs.

---

## HITL (owner — non-blocking for code green)

- Final policy / consent / FAQ legal copy.
- Confirm Metrica counter id.
- Optional nicer domain for Case B demo.
- Optional real ops numbers for Case A.
