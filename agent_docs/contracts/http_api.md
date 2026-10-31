# Contract: widget ↔ backend HTTP API

Status: REFINED in stage 0 (Planner 2026-10-29) · Architect note v1.2.1 (modes flags; estimate detail still S2)

Changelog:
- S0 ships `GET /health` only; chat/estimate remain specified here for S1/S2. Bitrix form is not part of this API (deferred off S0 landing).
- Architect v1.2.1: estimate request mode **flags** (D-020) + server-side clarification round cap (D-021); full estimate route still S2.
- Architect v1.3: no Bitrix event hook (D-024, D-027); leads are **not** part of this API — see `lead_form.md` (RU hosting, D-023); CORS origin = landing origin on RU hosting (tech domain during S0.3).

## Purpose
The only channel between the static landing and the EU backend. Carries redacted text only — never lead contacts.

## S0 surface
- `GET /health` — liveness JSON (no secrets).
- No chat/estimate routes yet; widget uses a configurable API base URL placeholder.

## Input
- Chat: dialog turns `{role, text}` (redacted, capped count/length), client session id (random, not linked to a person).
- Estimate: ТЗ text (redacted, capped length), session id; optional mode **fields** (not a single preset enum):
  - `clarification_policy`: `ask_now` | `defer_in_kp` (omit → config default; site = `ask_now`)
  - `output_format`: `html_blank` | `plain_text` (omit → config default; site = `html_blank`)
  - Clarification round limit is **server config** (`max_clarification_rounds`, site demo default 1), not a client-chosen unbounded loop.
- Origin (D-028, by `APP_ENV`): dev — CORS open, server bound to 127.0.0.1, no domain; prod — only `site_origin` from `config/app.yaml` (landing on RU hosting), missing → fail fast at start. Client IP taken from the trusted proxy header.

## Output
- Chat: `{reply, fallback, limits: {chat_left}}`; `fallback=true` → widget shows owner contacts.
- Estimate: streamed status / clarification events (when `ask_now`), then either:
  - `{kp_html` and/or `kp_plain_text`, `price_band`, `timeline_band`, `open_questions[]?}` — primary bands always when in-scope; open questions + lead-form CTA when gaps remain after round cap; **or**
  - `{rejected: category_key, message}`.
- Client-facing payloads must not mention fl.ru / analog order database (D-007).
- Health: liveness only.

## Errors
Machine codes the widget maps to Russian texts: `limit_chat`, `limit_estimate`, `too_long`, `empty`, `provider_unavailable`, `internal` (+ invalid mode value — S2). No stack traces or provider messages.

## Success check
TestClient: each error code, limit counters, CORS rejection, no raw input in logs; S2: flag omit → defaults; both flags override; round-cap path still returns bands.

## Open points
Transport for streaming (SSE vs chunked JSON) — S2/S3; versioned path prefix — S2; exact SSE event names for clarification turns — S2.
