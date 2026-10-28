# Contract: content (cases + FAQ)

Status: DRAFT (Architect v1.1) — SSOT + sync (D-008, D-018); landing in S0.

## Purpose
Single source of facts for the landing pages and the assistant KB.

## Shape
- `content/cases/<slug>.md`: front matter `{slug, title, status, tags[], demo_url?, portfolio_url?}` + sections «Задача бизнеса», «Решение», «Эффект», «Цифры» (only confirmed numbers), «Как это работает» (short).
- `content/faq/*.md`: entries `{id, question_variants[], answer, links[]}`.

## Rules
Every number and client name traceable to the portfolio case or the owner's answer. No PD, no analog-base data.

## Consumers
- Landing skill / build (writes or updates `ai_landing/` from these files).
- `kb` (loads at process start; reload on signal later).

## Sync (D-018)
MVP: edit here → regenerate landing → restart/reload KB. Do not scrape the public site. After `ai_landing` becomes its own repo: CI publish from `content/` (preferred) or webhook to reload KB.

## Not a content store
`agent_docs/drafts/landing-work/` is scratch for skill `package-landing-case` (`facts.md` / `brief.md` only). After a successful package, move that folder to `.trash/`. The bot KB does **not** copy cases elsewhere — it loads `content/` directly.

## Open points
Exact front matter keys (S0); FAQ list (owner, S0–S1); optional `dev/landing_build` vs skill-only generation.
