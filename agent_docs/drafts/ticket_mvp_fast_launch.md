# Ticket — MVP fast launch (scope & plan reopen)

Status: **ANSWERED** · Owner dialog closed 2026-11-28  
Architect input: `drafts/architect_brief_masterplan_v1_5_fast_launch.md`  
Planner (after v1.5 APPROVED): `drafts/planner_handoff_launch_stage.md`  
Supersedes old S2a note: `drafts/masterplan_v1_5_delta.md` (marked SUPERSEDED).

Context: estimator / real КП spun out; ship marketing site + FAQ chat sooner; freeze public paths for estimate mock → real KP later.

---

## Answers (owner-locked)

### Q1 — Defer S2
- **Yes.** Full in-repo estimator out of MVP.
- Instead: design stable API + **mock** estimate process (canned response); chat unchanged when mock is swapped.
- S2a / S2a_v2 / rewrite plans: historical / SUPERSEDED for this repo MVP.

### Q2 — EU architecture
- **Path split on one host** `api.agents-lab.ru` (DNS A → EU VPS; subdomain of owned `agents-lab.ru`, no extra registration).
- Caddy: `/chat*` → this repo; `/estimate*` → mock port now → KP service later.
- Chat and KP **not** one app. Mock may be a thin script here but separate upstream.
- Future parser / Telegram → external KP + service auth later (not CORS).

### Q3 — Masterplan
- Amend via @Architect using the brief → **v1.5**. Do not edit masterplan in coding chatter; replace old S2a v1.5 delta (do not merge it).

### Q4 — Tickets
| Id | Decision |
|---|---|
| T-S1-02 | Likely already done — HITL verify |
| Legal / D-029 | Keep draft + noindex until full KB re-read |
| T-S1-03 | Nice-to-have; explain = remind lead form after PD redaction |
| T-S1-01 | Design content→faq path; hand upload site OK; bot KB from `content/` (Actions later) |
| T-S1-04…06 | Later |

### Q5 — Branches
- Merge `fix/cr001-llm-api` for launch base.
- Keep `refactor/estimator-rewrite`; do not merge; do not delete.

### Extra locks (from follow-up)
- **Drop `form_sent`** from MVP; keep redacted **kb_miss** questions on EU.
- Lead only on RU; no EU access needed for lead handler.
- Chat access **temporary**: browser → EU, CORS = `https://www.agents-lab.ru`.
- Estimate: request **mode `mock`** → immediate canned body; not a response status mixed with pending/rejected.

---

## Next steps

1. Owner runs @Architect on `drafts/architect_brief_masterplan_v1_5_fast_launch.md` → `plans/masterplan.md` v1.5 + progress.  
2. After ✅: @Planner on `drafts/planner_handoff_launch_stage.md`.  
3. Git: merge `fix/cr001-llm-api` per launch instructions.
