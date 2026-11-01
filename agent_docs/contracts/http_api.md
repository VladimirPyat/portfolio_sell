# Contract: widget ↔ backend HTTP API

Status: REFINED in stage 1 (Planner 2026-10-31) · was REFINED in stage 0 · Architect notes v1.2.1 / v1.3

Changelog:
- S0 ships `GET /health` only; chat/estimate specified for S1/S2.
- Architect v1.2.1: estimate request mode **flags** (D-020) + server-side clarification round cap (D-021); full estimate route still S2.
- Architect v1.3: no Bitrix event hook (D-024, D-027); leads are **not** part of this API — see `lead_form.md` (RU hosting, D-023); CORS origin = landing origin on RU hosting.
- **S1**: `POST /chat` (server-side session, new message only), `POST /chat/miss/{miss_id}/form_sent` (no PD); response fields `intent` / `kind` / `action` / `miss_id` / `chat_left` / `session_id`; error codes fixed; client IP source pluggable (`guard.md`); own metadata-only access log, uvicorn access log off; no path prefix.

## Purpose
The only channel between the static landing and the EU backend. Carries redacted text only — never lead contacts, never form field values.

## Surface (S1)
| Method + path | Purpose |
|---|---|
| `GET /health` | liveness `{status: "ok"}` |
| `POST /chat` | one chat message → reply |
| `POST /chat/miss/{miss_id}/form_sent` | mark that the lead form was sent after a KB miss |

No versioned prefix in MVP. Estimate route → S2 (below).

## `POST /chat`
Request JSON: `{message: string, session_id?: string}` — `message` already redacted by the widget (server redacts again); `session_id` = value from the previous response (omit on first message). History is **not** sent by the client.

Processing order: client IP (config `ip.source`) → size check (`empty`, `too_long` → not counted) → daily limit check + count (`limit_chat`) → `guard` redaction → `assistant`.

Response 200:
```json
{"reply": "…", "intent": "off_topic|site_kb|own_project", "kind": "faq|objection",
 "action": null, "miss_id": "m_…", "chat_left": 17, "session_id": "…"}
```
- `reply` — Russian text; links only as markdown `[text](/path)` or `[text](https://…)`; the widget renders only these as anchors, everything else as text (no HTML from the model).
- `intent` — classifier label; `kind` present only for `site_kb`.
- `action` — `null` | `"feedback_form"` (KB miss → offer the lead form with the question prefilled) | `"estimator"` (recommend the «Оценить ТЗ» button).
- `miss_id` — only with `feedback_form`.
- `chat_left` — messages left today for this client (after counting this one).
- `session_id` — always; may differ from the request when the old session expired.

Errors (JSON `{error, chat_left?, session_id?}`):
| `error` | HTTP | When | Widget |
|---|---|---|---|
| `empty` | 400 | blank after trim | inline hint |
| `too_long` | 413 | > `chat.max_message_chars` | inline hint with the limit |
| `limit_chat` | 429 | daily limit reached (`chat_left: 0`) | lead-form CTA + contacts |
| `provider_unavailable` | 503 | LLM failed after retries / repair | «попробуйте позже» + lead-form CTA |
| `invalid` | 400 | malformed JSON / wrong field types (framework 422 remapped) | same as `internal` |
| `internal` | 500 | anything else | «попробуйте позже» + lead-form CTA |

No stack traces, provider messages, or echoed input in error bodies.

## `POST /chat/miss/{miss_id}/form_sent`
Request JSON: `{session_id: string}`. Called by `ai_landing/js/lead_form.js` after the lead handler returned `ok` and sessionStorage holds a pending miss. Carries **no** form values.
- 200 `{ok: true}` — marker appended (or already present — idempotent).
- 404 `{error: "not_found"}` — unknown / expired `miss_id` or session mismatch.
- Not counted against the chat limit. Same CORS as `/chat`.

## Estimate (S2 — unchanged spec)
- Request: ТЗ text (redacted, capped length), session id; optional mode **fields**: `clarification_policy` (`ask_now` | `defer_in_kp`), `output_format` (`html_blank` | `plain_text`); omit → config defaults; round limit = server config `max_clarification_rounds`.
- Output: streamed status / clarification events (when `ask_now`), then `{kp_html` and/or `kp_plain_text`, `price_band`, `timeline_band`, `open_questions[]?}` or `{rejected: category_key, message}`; error `limit_estimate`; invalid mode value.
- `estimate_limit_per_day: 0` = unlimited (hook defined in S1, used in S2). S1 widget «Оценить ТЗ» makes **no** backend call.
- Client-facing payloads must not mention fl.ru / analog order database (D-007).

## CORS and origin (D-028)
dev: `cors_origins: ["*"]`, no credentials, server bound to 127.0.0.1. prod: only `site_origin` (RU-hosted landing), missing → fail at start. Methods `GET, POST, OPTIONS`; header `Content-Type`.

## Logging
- uvicorn access log **off** (`--no-access-log` in `scripts/dev/run.sh` and later Docker CMD).
- Own access middleware: `{ts, method, route template, status, duration_ms}` — no query string, no body, no IP, no IP hash, no headers.
- Chat turn metadata → `assistant.md` §Metadata log. User text only in the KB-miss log (`assistant.md`).

## Success check
TestClient (mocked LLM): every error code and HTTP status; size errors not counted; limit counting + `chat_left`; session reuse / expiry → new id; `action` per route; `miss_id` + `form_sent` (200 / idempotent / 404 on mismatch); CORS dev vs prod (`OPTIONS` preflight); redaction applied server-side even when the client did not redact; captured logs contain no message text and no IPv4/IPv6 strings.

## Open points
Streaming transport for S2 (SSE vs polling); path prefix if a public API appears (post-MVP).
