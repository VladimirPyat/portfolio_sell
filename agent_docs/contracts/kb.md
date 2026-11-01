# Contract: kb (content → knowledge base for the assistant)

Status: REFINED in stage 1 (Planner 2026-10-31) · new contract (masterplan module `kb`, D-008, D-018)

Changelog:
- S1: first version — loader, entry model, TODO(owner) stripping, `site` flag, tag vocabulary, tag/keyword retrieval with related objections, link alias. No vectors.

## Purpose
Load `content/` once at process start and return small, relevant KB context for one question. Pure Python, no LLM, no network.

## Sources (S1)
- `content/faq/*.md` except `overview.md` (index) — `kind: faq` by default.
- `content/faq/objections/*.md` — `kind: objection`.
- `content/cases/*.md` — one entry per `##` section (`kind: case`).
- `content/site/about.md`, `content/site/contacts.md` — one entry each (`kind: site`).
- `content/site/assistant.md` — **not** retrieved: template replies + site map consumed by `assistant` (see `assistant.md`).
- Excluded: policy/consent placeholders, `lead_form.md`, `widget.md`, `docs/`, anything outside `kb.content_dir`.

## Entry model (in memory)
`{id, source_file, kind (faq|objection|case|site), topic, site (bool), tags[], case (slug|none), related[ids], links[], question, answer}`
- FAQ / objection entry (format → `content.md`): `## <question>` + `<!-- id: …; tags: […]; case: …; related: […]; links: […] -->` + answer paragraphs until the next `##`.
- `tags` = file front-matter `tags` ∪ entry `tags` ∪ {`topic`} (∪ {case slug} when `case` ≠ none).
- `site`: entry value overrides file front matter; default `true` for FAQ files, `false` for objection files. The KB includes **all** entries regardless of `site`; `site` only controls landing rendering.
- Case entries: `id = case-<slug>-<n>`, `question` = section heading, `tags` = case front-matter tags ∪ {slug}, `case = slug`, `links` = [`/cases/<slug>.html`] + `demo_url` + `tech_public[]` (if present); `nda` copied to entry meta.

## Normalisation
- Strip HTML comments and `TODO(owner): …` fragments (from the marker to the end of its line/paragraph). Entry whose answer is empty (or < 20 non-space chars) after stripping → **excluded**, counted in the load report.
- Link alias: `#lead-form` (and `/#lead-form`) → `kb.lead_form_path` (`/lead.html`) in `links` and in answer text.
- Allowed link shapes: root-absolute site paths (`/…`) and absolute `http(s)://` URLs. Others dropped with a warning (no text logged).
- Duplicate `id` → load error (fail fast, file + id in message).

## Vocabulary
`vocabulary()` → sorted unique tags over all loaded entries + topics + case slugs. Passed to the classifier; tags outside it are dropped by `assistant` before retrieval.

## Retrieval
`retrieve(query_text, tags[], case, kind) → {entries[], links[], ids[], context_text}`
1. Score each entry: `3 × |tags ∩ entry.tags| + 3 × (case match) + 2 × (topic in tags) + 1 × keyword overlap` (lowercase, tokens ≥ 3 chars, 5-char prefix stems; question + tags of the entry).
2. `kind = objection` → objection entries get +2; `kind = faq` → faq/case/site entries +1.
3. Take top `kb.max_entries` with score > 0. Then add related entries (both directions: objections whose `related` contains a selected id, and `related` ids of selected objections) up to `kb.max_related`.
4. Nothing scored → empty result; `assistant` treats it as a KB miss without calling the answerer.
5. `context_text` = entries rendered as `[id] Q: … A: … Links: …`, total ≤ `kb.max_context_chars` (drop lowest score first).
6. `links[]` = union of selected entries' links + site map paths (from `content/site/assistant.md`) — the allow-list for reply URLs.

Privacy routing: entries tagged `chat, pd, logs, history, policy` (`data_privacy-chat`, `obj-data-chat-logs` in current content) must rank first for questions about chat storage / history / logs / personal data; the classifier vocabulary includes these tags (auto from content). Integration test asserts it without depending on exact wording (tag / link `/policy.html` based).

## Load report
At start: counts per kind, excluded (TODO-only) count, vocabulary size, warnings count — metadata log only, no content text.

## Errors
Missing `kb.content_dir` / unreadable file / bad front matter / duplicate id → fail at start (`AppConfigError`-style, path in message). Empty KB (0 entries) → fail at start.

## Success check
Unit tests on a fixture content tree: parsing of comment metadata, `site` override, TODO stripping + exclusion, alias mapping, link filtering, duplicate id error, vocabulary, scoring order, related expansion both directions, objection boost, context cap. Integration: real `content/` loads without error; report counts > 0.

## Open points
Reload without restart (file watch / admin signal) — later; stemming quality on real dialogs (tune weights via miss log); `tech_public` / `nda` case fields pending owner ✅.
