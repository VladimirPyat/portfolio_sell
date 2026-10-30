# Stage 0 — Backend foundation + landing MVP

Status: STAGE_COMPLETE · Updated: 2026-10-30  
Owner note: copy/HITL polish continues by hand; next work = Stage 1.  

Frame: masterplan APPROVED (amended v1.2) · landing folded into S0.  
Instructions: `agent_docs/instructions/coder_0.md`, `tester_0.md`.

## 1. Goal

Stand up the Python/uv backend skeleton (`core`, `llm`, `guard`), pin runtime/dev deps (**no jinja2**), ship a **minimal** static marketing site under `ai_landing/` fed by `content/` SSOT — **exactly two commercial cases** in the funnel «найти клиента → удержать посетителя», class-based CSS, offline gates + Qwen live smoke + PD vectors + site check.

## 2. Marketing frame (LOCKED)

Commercial stake: **client problems we close** and how that helps **save money or earn more**. Numbers allowed as **supporting** evidence under business copy — never as hero tech metrics (no F1/accuracy-first).

| Case | Slug | Funnel | Angle |
|---|---|---|---|
| **A** | `order-scout` | Outbound: find + pre-qualify opportunities | Self-built scout over Telegram channels, freelance/order boards, and similar sources — **never name** a specific marketplace/site. |
| **B** | `site-assistant` | Onsite: retain visitor → lead | Site helper: FAQ, assortment from real price list, path to demo КП; aligns with widget. |

**Not on landing:** reviews-analytics / hackathon / bank brand story.

**Widget (S0 shell; live S1):** «помощник для вашего сайта» — questions, assortment, demo КП. **«Демо за вечер»** pitch lives **primarily in the widget**, not a heavy homepage section.

**Legal / PD / consents:** owner HITL later; placeholders OK in S0 (**non-blocking**).

## 3. Case copy guidance (LOCKED for coder/content)

### A — `order-scout` (facts from `/work/fl_parse` readme + owner narrative)

**What the repo actually is (sanitized):** CLI that loads a search page (Selenium URL or local HTML), collects project/order card URLs, fetches cards, parses structured metadata into **CSV**, skips already-seen ids, respects a max-batch limit, logs runs; designed for repeat/cron use. Built **for our own** lead/order intake — not a third-party product case.

**Publishable problem → value (business-first):**
- Problem: suitable orders/leads are scattered; manual browsing burns time; easy to miss fits; raw pages are awkward to triage.
- Solution: automated collect → structured table of opportunities → focus human time on warm fits; «сделали для себя».
- Sources in copy: only generic («Telegram-каналы», «доски заказов / фриланс», «другие ленты») — **no brand names**.

**Numbers:** README has **no** throughput/% metrics. Do **not invent**. Optional supporting facts only if owner later supplies (e.g. batch size from their ops). Supporting technical color (CSV, dedup, scheduled runs) stays in «Как это работает», subordinate.

**Status:** `self_tool` / internal.

### B — `site-assistant` (facts from portfolio `catalog-agent`)

**Problem → value:** visitor cannot find the right SKU in a large price list / managers stuck on «есть ли X?» / naive bots invent products → lost visits and wasted sales time. Assistant answers from the **real** catalog only → visitor stays → lead; managers free for closing.

**Supporting numbers (real, subordinate — not hero headline):**
- ~1000 products, 5 categories  
- ~3 s typical answer  
- 97.8% exact match vs gold DB query on forum-style phrasings (define in footnote; not «accuracy in production sales»)  
- Public demo limit: 20 requests/day  
- Status: pet / working demo  

**Demo URL (S0):** `http://193.228.139.99/` — **publish direct link** on the case page. Optional nicer domain later (**non-blocking**; does not block Phase B).

## 4. Scope

### In

| Area | Deliverable |
|---|---|
| Tooling | `pyproject.toml` + `uv.lock`; `scripts/dev/*` |
| `core` | Settings, YAML load, metadata-only logging |
| `llm` | Registry; OpenAI-compat; Qwen flash+plus via task YAML; smoke → flash intent |
| `guard` | PHONE, EMAIL, TELEGRAM/@, NUMERIC_ID; PD vectors |
| `api` | `GET /health` only |
| `content/` | `order-scout` + `site-assistant` + FAQ/policy/consent shells + site/widget blurbs |
| `landing` | Static HTML/CSS/JS; page map §7; class-based CSS; widget shell + PD filter; no Bitrix |
| `dev/site_check` | No secrets/webhooks/CDN frameworks |

### Out

jinja2/proposal (S2); Bitrix form + test lead (later); notify (S3); KB+chat API (S1); estimator (S2); inventing logos or scrape-target brands; inventing Case A metrics.

### Contacts (fixed)

`vpyatnitsky@yandex.ru` · `https://t.me/v_pyatnitsky` · optional GitVerse.

## 5. Libraries & models

**Runtime:** `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `pyyaml`, `openai`, `httpx`.  
**Dev:** `pytest`, `pytest-asyncio`, `respx`, `ruff`, `mypy`, `bandit`, `types-PyYAML`.  
**Not S0:** `jinja2`.

**Qwen:** placeholders `qwen-flash` / `qwen-plus` in YAML until coder verifies ids. Intent: smoke+assistant → flash; TZ/КП → plus (S2+). One `QWEN_API_KEY`.

## 6. Exit criteria (accepted deltas)

| Criterion | S0 |
|---|---|
| Offline | `scripts/dev/check.sh` green |
| Live smoke | ≥1 Qwen (flash via config) |
| PD | vectors + widget mirror |
| Site | `site_check` + HITL |
| Bitrix test lead | Deferred |
| Cases | `order-scout` + `site-assistant` under locked frame |

## 7. Landing map (LOCKED)

**Pages:** `index`, `cases/`, `cases/order-scout.html`, `cases/site-assistant.html`, `faq` shell, contacts (anchor OK), `policy`/`consent` placeholders, widget assets.

**Home:** nav → hero (light helper mention) → services → two case cards → contacts → footer. No heavy «демо за вечер» section. Widget callout for offer/helper.

**CSS:** separate sheets; class on every styled element.

## 8. Masterplan deltas (record)

No Bitrix test lead in S0; smoke ≥1 Qwen; jinja2 stays S2; commercial case set = funnel A/B; demo-offer in widget.

## 9. Bitrix later (checklist only)

Native CRM form; no webhook in JS; consent→policy; Metrica mask; outgoing event + secret; optional notify lead-ID-only.

## 10. Phase B

**Status:** instructions written after user ✅.  

**Run next:** @Coder → `agent_docs/instructions/coder_0.md`; then @Tester → `tester_0.md`.  

**Non-blocking / HITL later:** legal copy; optional demo domain polish; optional owner numbers for Case A; Metrica id confirm.  

**Drafts for human → `.cursor/`:** `agent_docs/drafts/cursor_rules/notes/landing-site-css-split-S0.md`; `…/rules/paths-access-Project-folders-append-S0.md` (`content/site/`).

## 11. Verification (preview)

`check.sh`; Qwen smoke; `site_check`; HITL landing + PD warning + Case B demo link works.

## 12. Risks

Case A overclaim without metrics; naming marketplaces; IP demo looks unpolished (mitigate later with domain); legal placeholders look final.
