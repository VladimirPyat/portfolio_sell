# Contract: content (cases + FAQ)

Status: REFINED in stage 0 (Planner 2026-10-30 final) · was DRAFT (Architect v1.1)

Changelog:
- Locked S0 cases: `order-scout` (outbound self-tool) + `site-assistant` (onsite retention).
- Business-first copy; supporting numbers OK; no marketplace brand names; no hackathon-reviews case.
- Case B demo: direct portfolio URL in S0; nicer domain optional later.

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

## Rules
Traceable numbers only. No PD, no analog base. No fake logos. Tech metrics never as the hero line.

## Consumers
Landing (S0); `kb` from S1.

## Open points (non-blocking)
Owner legal/consent/PD requisites; optional Case A ops numbers; optional nicer demo domain for B.
