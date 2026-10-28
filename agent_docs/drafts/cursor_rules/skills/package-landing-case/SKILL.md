---
name: package-landing-case
description: Turn a local project (or an existing portfolio case) into marketing content/ + ai_landing case page — business problem first, not technical metrics. Use when the user asks to add or update a case on the marketing site.
---

# Package a case for the marketing landing

Runs in the **main chat agent**. Talk to the user in Russian; write work files in English (site texts inside them in Russian).

## Where things live (do not create a third case archive)

| Path | Role | Keep? |
|---|---|---|
| `content/cases/<slug>.md` | **Only lasting source of truth** for the case text. Landing pages and the bot KB both use this. | Yes (git) |
| `content/faq/*.md` | Same for FAQ. | Yes (git) |
| `ai_landing/` | HTML/CSS/JS **view** of `content/` (cards, case pages, widget). Not a second knowledge base. | Yes, but gitignored here until its own repo |
| Bot KB (`src/kb/`) | **Reads `content/` at runtime.** No separate copy of cases. | Code only |
| `agent_docs/drafts/landing-work/<slug>/` | **Scratch only** while packaging: `facts.md`, `brief.md`. Not the case library. | **No — delete after success** |

If `content/` and `ai_landing/` disagree, **`content/` wins**. Fix the markdown, then refresh the HTML.

Input: a **local project path** and/or an existing portfolio case under `/work/portfolio` (read-only allowlist). Do not clone repos.

Reference (adapt, do not copy tone): `/work/portfolio` skill `package-project` and rule `portfolio-site.mdc`. Emphasize **business pain → solution → client effect**; stack/accuracy metrics are optional footnotes.

## Step 1. Slug and mode

- Slug: kebab-case from the business purpose. Confirm with the user.
- Mode: **update** if `content/cases/<slug>.md` exists; else **new**. (HTML under `ai_landing/` alone does not count as the source.)

## Step 2. Scratch notes (temporary)

1. Create work dir `agent_docs/drafts/landing-work/<slug>/`.
2. Prefer portfolio case page + project README / architecture / results `.md` (one level deep). Do **not** read application source except for screenshot paths if the user asks.
3. Write **only here**: `facts.md` (purpose, business problem, short pipeline, stack, metrics with sources, links, gaps).

## Step 3. Questions (3–6)

Ask only what docs do not answer. Typical set:

1. Business problem phrasing (2–3 options).
2. Can the client/company be named?
3. Which metrics to publish (prefer business outcomes over model F1 when both exist).
4. Status: pet / hackathon / commercial / internal.
5. Public demo URL (https preferred; warn if http/IP).
6. Optional quote/review/award (omit if none).

## Step 4. Brief → content (SSOT) → landing view

1. Write `brief.md` in the scratch folder (subagent/page input).
2. Create/update **`content/cases/<slug>.md`** per `agent_docs/contracts/content.md` (Задача бизнеса, Решение, Эффект, Цифры, Как это работает). This is the durable artifact.
3. Create/update **`ai_landing/`** pages from that markdown (case HTML + index card) per `landing-site.mdc`. Do not invent numbers; no analog-base data; no PD.
4. Do **not** write a second case body into `agent_docs/` (plans, reports, etc.).

## Step 5. Validate and clean scratch

1. Run `uv run --locked python -m dev.site_check` when available.
2. Confirm `content/cases/<slug>.md` has complete front matter (KB will load it later as-is).
3. **Remove the scratch folder** so drafts do not pile up:
   `mkdir -p .trash && mv agent_docs/drafts/landing-work/<slug> .trash/landing-work-<slug>-$(date +%Y%m%d)`
4. Summarize for the user in Russian: what landed in `content/` + `ai_landing/`, open TODOs (screenshots, demo TLS).

**Constraints:** never write secrets into `ai_landing/`; never read `.env`; portfolio and other repos are read-only; never treat `landing-work/` as the case database.
