# Contract: widget ↔ backend HTTP API

Status: DRAFT (Architect v1)

## Purpose
The only channel between the static landing and the EU backend. Carries redacted text only.

## Input
- Chat: dialog turns `{role, text}` (redacted, capped count/length), client session id (random, not linked to a person).
- Estimate: ТЗ text (redacted, capped length), session id.
- Origin: the landing domain only (CORS); client IP taken from the trusted proxy header.

## Output
- Chat: `{reply, fallback, limits: {chat_left}}`; `fallback=true` → widget shows owner contacts.
- Estimate: streamed status events, then either `{kp_html, price_band, timeline_band}` or `{rejected: category_key, message}`.
- Health: liveness only.

## Errors
Machine codes the widget maps to Russian texts: `limit_chat`, `limit_estimate`, `too_long`, `empty`, `provider_unavailable`, `internal`. No stack traces or provider messages.

## Success check
TestClient: each error code, limit counters, CORS rejection, no raw input in logs.

## Open points
Transport for streaming (SSE vs chunked JSON) — S3; versioned path prefix — S2.
