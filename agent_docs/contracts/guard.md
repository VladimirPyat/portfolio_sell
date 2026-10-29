# Contract: guard (PD redaction, caps, limits)

Status: REFINED in stage 0 (Planner 2026-10-29) · was DRAFT (Architect v1)

Changelog:
- S0: freeze minimal PD type list; widget JS must mirror placeholders; limit counters may be implemented but chat/estimate routes are S1/S2.

## Purpose
Second line of PD protection after the widget, input caps, per-IP daily limits.

## Input
Raw text from a request; client IP; operation (`chat` | `estimate`).

## Output
`{text_redacted, redactions: [{type, count}]}` or a rejection code (`limit_chat`, `limit_estimate`, `too_long`, `empty`).

## Rules
- Placeholder format `[TYPE_REDACTED]` — identical in widget and guard.
- **PD types (S0 frozen):**
  - `PHONE` — RU/international phone-like patterns
  - `EMAIL`
  - `TELEGRAM` — `t.me/...` and `@username` (reasonable username charset)
  - `NUMERIC_ID` — long digit runs (threshold in implementation + vectors; avoid redacting short years/prices where tests say so)
- Shared vectors: `tests/fixtures/pd_vectors.json` (input → expected output); Python tests + widget must stay aligned.
- IP stored only as a hash with a daily rotating salt, in memory; counters reset daily (MVP accepted).

## Success check (S0)
Vectors pass in Python unit tests; widget JS uses the same types/placeholders (manual or light harness via site_check / fixture mirror). Full automated widget parity harness → S1 if needed.

## Open points
Widget automated parity method (S1); exact `NUMERIC_ID` length threshold tuned by vectors.
