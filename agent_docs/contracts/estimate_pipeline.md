# Contract: estimate pipeline (estimator → analogs → pricing → proposal)

Status: DRAFT (Architect v1.1) — tag-based analogs (D-017); no vector search.

## Purpose
Turn a redacted ТЗ into a КП with price and timeline bands; numbers come from code, not from the LLM.

## Steps and shapes
1. Classification + tagging → `{is_target, category_key, tags[]}`.
   - `category_key` / exclusion keys from taxonomy seeded by `ai_price_count` (`ai_classes.json`): e.g. text analysis, computer vision, assistants, voice, other; plus skip_* exclusions.
   - `tags[]` ⊂ frozen vocabulary in `config/` (examples: automation, crm, bitrix, voice_bot, rag, text_matching, ocr, catalog, analytics, integration). LLM proposes tags; code validates against the vocabulary (unknown tags dropped).
2. Non-target → `{rejected: category_key, message}` (fixed texts), stop.
3. Analysis + architecture + effort → `{risks[], questions[], stages[{name, description, complexity, hours_min, hours_max}], assumptions[]}`. Optional web search (Serper / native), capped.
4. Analogs lookup `(category_key, tags)` → `{n_similar, price_band, days_band, confidence}` — **aggregates only**.
   - Match: same category, then rank by tag overlap (Jaccard or count); take top-K.
   - **No vector / embedding search** (D-017).
   - Runtime index rows have no free-text description in prompts or КП.
5. Pricing `(effort, analog band, config/pricing)` → `{price_min, price_max, weeks_min, weeks_max, basis[]}`.
6. Proposal render → HTML (Jinja2, print CSS, disclaimer «не является офертой»).

## Errors
Schema violation after repair → `provider_unavailable`; empty analog set → pricing from rules only, `confidence=low`.

## Success check
Classifier+tagger eval vs labeled set; judge rubric on sample ТЗ; pricing unit tests; assert no analog title/description appears in КП or prompts; assert lookup never calls an embedding API.

## Open points
Exact tag vocabulary and rates (owner, S2); merging step 3 into fewer LLM calls; search cap; КП section list; how the built index is copied to the EU server (out of git).
