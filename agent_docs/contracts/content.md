# Contract: content (cases + FAQ)

Status: REFINED in stage 0 (Planner 2026-10-30 final) · was DRAFT (Architect v1.1)

Changelog:
- Locked S0 cases: `order-scout` (outbound self-tool) + `site-assistant` (onsite retention).
- Business-first copy; supporting numbers OK; no marketplace brand names; no hackathon-reviews case.
- Case B demo: direct portfolio URL in S0; nicer domain optional later.
- Architect v1.3 (S0.3): `content/site/` gains lead-form copy (labels, consent text, thanks/error texts); Bitrix mentions removed; policy/consent must name the real data flow (lead form → RU hosting → Yandex Mail; spool on failure) before the real domain goes live.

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

## Rules
Traceable numbers only. No PD, no analog base. No fake logos. Tech metrics never as the hero line. No secrets (SMTP, hosting) in `content/`.

## Consumers
Landing (S0); `kb` from S1.

## Open points (non-blocking)
Owner legal/consent/PD requisites; optional Case A ops numbers; optional nicer demo domain for B.
