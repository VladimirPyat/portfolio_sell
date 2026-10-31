# Contract: estimate pipeline (estimator → analogs → pricing → proposal)

Status: DRAFT (Architect v1.2.1; v1.3 note) — tag-based analogs (D-017); modes (D-020); round cap + lead-form CTA (D-021); parser reuse (D-019).

Changelog: v1.3 — CTA target is the site lead form (D-023), not Bitrix (D-027); `bitrix` stays only as a possible analog **tag**.

## Purpose
Turn a redacted ТЗ into a КП (or brief text) with price and timeline bands; numbers come from code, not from the LLM. Modes and clarification rounds change UX and render shape only — not pricing rules. The client always gets a primary estimate when the ТЗ is in-scope; remaining unknowns are listed, not used as an excuse to skip bands.

## Modes (D-020)

Orthogonal **flags/fields** (HTTP and internal callers). Defaults from **config**; omit on the request → config values. Site config default: `ask_now` + `html_blank`. Not a single preset enum only (optional convenience presets may wrap the same two fields later, but the wire contract is the two flags).

| Axis | Name | Values | Meaning |
|---|---|---|---|
| Clarification policy | `clarification_policy` | `ask_now` | May ask clarifying questions before/during estimate (site SSE UX), up to config round cap. |
| | | `defer_in_kp` | No interactive Q loop; list unresolved points in `open_questions[]` and inside the КП / plain result. |
| Output format | `output_format` | `html_blank` | Jinja «бланк» HTML + print CSS. |
| | | `plain_text` | Short text suitable for a spreadsheet / table row. |

Caller examples:

- Site widget: omit flags → config (`ask_now`, `html_blank`) + SSE.
- Future parser (S4): send `defer_in_kp` + `plain_text` (no SSE UX).

Modes must **not** put final ₽ in the LLM (D-006). Pricing stays deterministic for every mode.

## Clarification rounds (D-021)

- `max_clarification_rounds` in config (site demo default **1**).
- Under `ask_now`: at most that many interactive clarification cycles; each cycle may produce `questions[]` for the widget.
- After the cap (or when policy is `defer_in_kp`): leftover gaps → `open_questions[]`, written into КП / plain text («надо будет прояснить…»).
- Pipeline **still** finishes: effort → pricing → proposal with primary price/timeline bands (internally blended with analog history).
- КП / widget CTA: site lead form (D-023) for a detailed case review — estimate is preliminary, not empty bot chatter.
- **Never** disclose fl.ru, the analog order database, or that bands come from scraped bids (D-007). Client-facing copy stays aggregate experience language only.

## Steps and shapes
1. Classification + tagging → `{is_target, category_key, tags[]}`.
   - `category_key` / exclusion keys from taxonomy seeded by `ai_price_count` (`ai_classes.json`): e.g. text analysis, computer vision, assistants, voice, other; plus skip_* exclusions.
   - `tags[]` ⊂ frozen vocabulary in `config/` (examples: automation, crm, bitrix, voice_bot, rag, text_matching, ocr, catalog, analytics, integration). LLM proposes tags; code validates against the vocabulary (unknown tags dropped).
2. Non-target → `{rejected: category_key, message}` (fixed texts), stop.
3. Analysis + architecture + effort → `{risks[], questions[], open_questions[], stages[{name, description, complexity, hours_min, hours_max}], assumptions[], clarification_rounds_used}`. Optional web search (Serper / native), capped.
   - `ask_now`: interactive cycles ≤ `max_clarification_rounds`; then residual → `open_questions[]`.
   - `defer_in_kp`: skip interactive clarification; gaps → `open_questions[]`.
4. Analogs lookup `(category_key, tags)` → `{n_similar, price_band, days_band, confidence}` — **aggregates only**.
   - Match: same category, then rank by tag overlap (Jaccard or count); take top-K.
   - **No vector / embedding search** (D-017).
   - Runtime index rows have no free-text description in prompts or КП; source of bands never exposed to the client (D-007).
5. Pricing `(effort, analog band, config/pricing)` → `{price_min, price_max, weeks_min, weeks_max, basis[]}`.
6. Proposal render by `output_format`:
   - `html_blank` → HTML (Jinja2, print CSS, disclaimer «не является офертой»; `open_questions` when present; lead-form CTA).
   - `plain_text` → short text for a table/spreadsheet row (bands + deferred questions summary; no analog free text).

## Errors
Schema violation after repair → `provider_unavailable`; empty analog set → pricing from rules only, `confidence=low`. Unknown mode value → reject (4xx) or ignore invalid and use config default — S2 picks one and documents it in `http_api.md`.

## Success check
Classifier+tagger eval vs labeled set; judge rubric on sample ТЗ; pricing unit tests; assert no analog title/description / fl.ru / «база заказов» appears in КП, plain_text, or client-facing prompts; assert lookup never calls an embedding API; assert both clarification policies and both output formats are reachable without a second pipeline; assert round-cap path still emits bands; assert LLM output never contains final ₽.

## Open points
Exact tag vocabulary and rates (owner, S2); merging step 3 into fewer LLM calls; search cap; КП section list + lead-form CTA wording; how the built index is copied to the EU server (out of git); config key names / file for mode defaults and `max_clarification_rounds`; SSE events for clarification turns; plain_text column layout; S4 sink for brief results (parser stage only).
