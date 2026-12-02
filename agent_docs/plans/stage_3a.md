# Stage 3a — MVP thin launch (chat prod + mock estimate)

Status: **INSTRUCTIONS_READY** · Updated: 2026-11-30 · Phase A ✅ (owner answers Q1–Q6) · Phase B instructions ready  
Instructions (run order): `instructions/coder_3a_a_backend.md` → `instructions/coder_3a_b_deploy_widget.md` → `instructions/tester_3a.md`.  
Frame: masterplan **v1.5 APPROVED (amended)** §3 S3a + D-030…D-032; locks L-01…L-26; handoff `drafts/planner_handoff_launch_stage.md`.  
Contracts: `http_api.md`, `assistant.md` — REFINED in S3a.  
**Do not** edit `plans/masterplan.md`.

## 1. Goal

Ship production FAQ chat on `https://api.agents-lab.ru` + stable mock `POST /estimate`, drop EU `form_sent`, CORS for **www and apex**, merge `fix/cr001-llm-api` first. Legal/rule full audit deferred after launch works.

## 2. Owner locks (Phase A answers — do not reopen)

| Id | Lock |
|---|---|
| CORS | Allowlist **both** `https://www.agents-lab.ru` and `https://agents-lab.ru` |
| DNS | A record `api` → **`193.228.139.99`** (owner creates DNS; agents do not). Document in `manuals/deploy.md` (Russian) |
| Mock | `scripts/mock_estimate/` + stdlib HTTP, port **8081**, no new packages |
| Caddy | Everything public HTTP(S) through Caddy (option B). Repo `Dockerfile`/`compose.yaml`/`Caddyfile` for `api.agents-lab.ru` path split OK; coexist with other upstreams (placeholder old demos → **8088**). Cutover nuances = owner HITL checklist, not over-specified |
| Deploy actors | Owner runs VPS/DNS; agents prepare repo + manuals only |
| Git | Merge `fix/cr001-llm-api` first; never merge `refactor/estimator-rewrite` |
| Legal/rules | Smoke what works; full audit later; draft/noindex OK |

## 3. Architecture

```text
Browser (https://www.agents-lab.ru | https://agents-lab.ru)
  │  CORS: both origins
  ├─ /chat* /health*  ──Caddy──► chat :8080
  └─ /estimate*       ──Caddy──► mock :8081
Other demos on same VPS: move off :80 (e.g. bind → :8088); refine during owner deploy.
```

## 4. Exit criteria

| # | Criterion | How |
|---|---|---|
| 1 | `fix/cr001-llm-api` merged; rewrite untouched | git |
| 2 | No `form_sent` | offline + site_check + HITL |
| 3 | Prod chat works | prod smoke + HITL |
| 4 | Mock canned for `mode: mock` | unit + prod `/estimate` |
| 5 | Path split; CORS both origins; DNS/TLS | HITL + `manual_testing.md` § S3a |
| 6 | `scripts/dev/check.sh` green | offline |
| 7 | DNS steps in `manuals/deploy.md` (IP 193.228.139.99) | docs review |

## 5. Out of scope

Real КП; estimator-rewrite merge; RU chat proxy; full legal/`.cursor/` rewrite; new packages; agents SSH to VPS.

## 6. Docs / rule drafts

Coder updates manuals (deploy DNS/TLS/Caddy, architecture, configuration, quickstart, manual_testing § S3a, index). Rule drafts already under `drafts/cursor_rules/` — owner copies later (non-blocking).

---

Phase B complete when instructions exist and progress shows `INSTRUCTIONS_READY`.
