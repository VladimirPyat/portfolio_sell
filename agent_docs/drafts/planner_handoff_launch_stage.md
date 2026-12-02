# Planner handoff — launch stage **S3a** (after masterplan v1.5)

Status: READY · `plans/masterplan.md` = **v1.5 APPROVED (amended)** · Stage id: **S3a**  
Authority: `drafts/architect_brief_masterplan_v1_5_fast_launch.md` (owner locks L-01…L-26) + masterplan §3 S3a / D-030…D-032.

## Stage goal

Thin launch for this repo: production chat on `https://api.agents-lab.ru` + mock `POST /estimate` upstream + site `apiBase` / CORS + remove `form_sent` + merge `fix/cr001-llm-api` + deploy smoke. **Not** real КП. S2 remains deferred/SUPERSEDED; S3 soft-launch wrap follows after S3a.

## Phase A should cover

1. Refine `http_api.md`: drop `form_sent`; document `/chat` + CORS origin `https://www.agents-lab.ru`; frame `POST /estimate` with request **`mode: "mock"`** (or equivalent) → canned response; leave streaming/`pending`/`rejected` as future additive notes.
2. `system_design.md`: deepen Caddy path split / mock process placement (Architect left overview only).
3. Widget / `config.js` / bundle script: prod `apiBase = https://api.agents-lab.ru`.
4. Remove or no-op `lead_form.js` EU `form_sent` call; keep miss → `/lead.html` prefill if still desired.
5. Mock estimate: separate small process/port + Caddy upstream; canned body; how to disable without chat redeploy. Prefer location outside chat package (`scripts/` or small service dir — Architect flag).
6. Deploy notes for owner: DNS A `api` → EU IP; Caddy TLS; `site_origin`; retire other demos over time.
7. Tickets: HITL check T-S1-02; optional T-S1-03; T-S1-01 path note (content → KB vs hand upload `faq.html`); legal remains draft (`drafts/legal_review.md`).
8. Git step in instructions: merge `fix/cr001-llm-api` before feature work on launch; do **not** merge `refactor/estimator-rewrite`.
9. Rule drafts (propose under `drafts/cursor_rules/`, do not edit `.cursor/`): `pd-boundary` — remove `form_sent` from D-004 exception wording; `tooling` — Caddy `/chat*` vs `/estimate*` path split note.

## Out of scope for S3a

- External KP implementation, parser auth, RU chat proxy (unless owner reopens L-14).
- Estimator rewrite / S2a eval gates / merging obsolete `drafts/masterplan_v1_5_delta.md`.
- Removing draft/noindex legal pages (owner KB read later).
- jinja2 / real КП HTML.

## Next after Phase A ✅

`plans/stage_3a.md` + `instructions/coder_*.md` + `tester_*.md` for **S3a**. Then S3 exit without E2E «настоящее КП».
