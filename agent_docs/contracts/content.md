# Contract: content (cases + FAQ)

Status: REFINED in stage 1 (Planner 2026-10-31) · was REFINED in stage 0 · DRAFT (Architect v1.1)

Changelog:
- Locked S0 cases: `order-scout` (outbound self-tool) + `site-assistant` (onsite retention).
- Business-first copy; supporting numbers OK; no marketplace brand names; no hackathon-reviews case.
- Case B demo: direct portfolio URL in S0; nicer domain optional later.
- Architect v1.3 (S0.3): `content/site/` gains lead-form copy (labels, consent text, thanks/error texts); Bitrix mentions removed; policy/consent must name the real data flow (lead form → RU hosting → Yandex Mail; spool on failure) before the real domain goes live.
- **S1**: FAQ + objection entry format fixed (§FAQ and objections); `site` visibility flag at file + entry level *(proposal, pending owner ✅)*; optional case fields `tech_public[]`, `nda` *(proposal, pending owner ✅)*; new `content/site/assistant.md` (bot template replies + site map); link format root-absolute; `#lead-form` alias → `/lead.html` handled by `kb`; TODO(owner) never shown by the bot. Consumer details → `kb.md`.

## Purpose
Single source of facts for the landing pages and the assistant KB.

## Shape
- `content/cases/<slug>.md` front matter:
  - `slug`, `title`, `status`, `tags[]`
  - optional `demo_url`, `portfolio_url`, `funnel_role` (`outbound_leads` | `onsite_retention`)
- Body (RU): «Задача бизнеса», «Решение», «Эффект», optional «Цифры» (supporting only), «Как это работает».
- S0 files:
  - `content/cases/order-scout.md` — self-built order/lead scout; sources only generic; facts from fl_parse capability (search→cards→CSV, dedup, batch limit, schedulable) + owner narrative. **No invented metrics** (repo has none). **No site brands.**
  - `content/cases/site-assistant.md` — catalog/site assistant reframed for retention; supporting numbers from portfolio catalog-agent; `demo_url: http://193.228.139.99/` (direct link).
- `content/faq/*`, `content/site/*` — shells / widget blurb / policy placeholders.
- `content/site/` lead-form copy (S0.3; file name by Planner): field labels and hints (phone required; optional email, Telegram, MAX in any combination; optional name, message «без конфиденциальных данных»), consent checkbox text with links to policy/consent, thanks text, error texts per `lead_form.md` codes, fallback contacts. Contacts SSOT stays `content/site/contacts.md` (recipient mailbox = the address shown there).

### Case fields added in S1 (proposal, pending owner ✅)
- `tech_public: [<url>, …]` — optional public links (GitHub repo, article) the bot may give for deep technical questions.
- `nda: true|false` — optional; `true` → the bot says details are under NDA and offers the lead form. Owner fills; never invented. Missing → `false`, no links.

### FAQ and objections (S1)
- Files: `content/faq/<topic>.md` (base answers), `content/faq/objections/<topic>.md` (objections); `content/faq/overview.md` = human index (not loaded by `kb`).
- Front matter: `slug`, `title`, `status`, `topic`, `tags[]`; optional `kind` (`faq` default | `objection`), `site` (`true` default for FAQ files, `false` for objection files).
- Entry: `## <question in Russian>` → next line an HTML comment
  `<!-- id: <topic>-<kebab>; tags: [..]; case: <slug|none>; related: [<ids>]; links: [<links>]; site: <true|false> -->`
  → answer paragraphs until the next `##`. `id` and `tags` required; `case` default `none`; `related` (objections → base answers; optional on FAQ) default `[]`; `links` default `[]`; per-entry `site` overrides the file value *(proposal)*.
- `id` unique across all FAQ + objection files.
- Links: root-absolute site paths (`/cases/site-assistant.html`, `/lead.html`) or absolute `http(s)://`. `#lead-form` is an accepted legacy alias for the lead form (mapped by `kb`); new entries use `/lead.html`.
- `TODO(owner): …` marks owner-only gaps: the bot never shows them (stripped); an entry whose answer is only TODO is excluded from the KB. Landing renders only `site: true` entries without TODO (when the FAQ page is generated).
- Voice «мы»; business tone; no PD; no analog base / marketplace names (D-007).
- Sensitive entries (e.g. `tech-no-bypass`) may be `site: false` per entry *(proposal)* — still in the KB.

Status of S1 proposals: `site` flag (file + entry) — ✅ owner 2026-11-01; case `tech_public` / `nda` — ✅ owner 2026-11-01.

### `content/site/assistant.md` (S1, new)
Russian owner-editable copy for the bot, one `## <section_id>` per template: `off_topic`, `provocation`, `own_project` (recommend the «Оценить ТЗ» button), `kb_miss` (offer to send the question via the form), `tech_detail_miss` (GitHub / articles / NDA / form), `site_map` (list `- [title](/path)` of public pages). Required by `assistant` at start. Widget-side texts (limit, errors, estimator stub) stay in `content/site/widget.md` and are hand-synced into widget JS.

## Rules
Traceable numbers only. No PD, no analog base. No fake logos. Tech metrics never as the hero line. No secrets (SMTP, hosting) in `content/`.

## Consumers
Landing (S0); `kb` + `assistant` templates from S1 (`kb.md`, `assistant.md`).

## Open points (non-blocking)
Owner legal/consent/PD requisites; optional Case A ops numbers; optional nicer demo domain for B; owner review of FAQ/objection wording (S1 code must not depend on final wording); mechanical `#lead-form` → `/lead.html` cleanup after review; a generic FAQ entry about deep technical questions (GitHub / articles / NDA) — owner/content task; `faq.html` regeneration from content (`site: true` only) — timing per owner.
