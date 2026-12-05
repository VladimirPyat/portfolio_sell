# Contract: widget ↔ public HTTP API (chat + mock estimate)

Status: REFINED in stage 3a (Planner 2026-11-29) · was REFINED in stage 1 · Architect notes v1.2.1 / v1.3 / v1.5

Changelog:
- **S3a (v1.5):** drop `POST /chat/miss/{miss_id}/form_sent` (D-031); public host `api.agents-lab.ru`; Caddy path split — chat process serves `/chat` + `/health` only; `POST /estimate` is a **separate** upstream (mock now, external KP later) (D-030); request `mode: "mock"` → canned JSON (no SSE); prod CORS allowlist = `https://www.agents-lab.ru` **and** `https://agents-lab.ru` (owner ✅); primary `site_origin` = www (D-032, temporary browser→EU).
- S0 ships `GET /health` only; chat/estimate specified for S1/S2.
- Architect v1.2.1: estimate request mode **flags** (D-020) + clarification round cap (D-021) — **deferred** with real KP / reopen; not required for mock launch.
- Architect v1.3: no Bitrix; leads → `lead_form.md` (RU hosting); CORS = landing origin.
- **S1:** `POST /chat` (server-side session); response fields `intent` / `kind` / `action` / `miss_id` / `chat_left` / `session_id`; own metadata-only access log; uvicorn access log off.

## Purpose
The only channel between the static landing and the **EU public API host**. Carries redacted text only — never lead contacts, never form field values. Leads stay on RU (`lead_form.md`).

## Public surface (S3a)

One hostname: `https://api.agents-lab.ru` (DNS A → EU VPS). Path split in **Caddy** (not one merged app process):

| Method + path | Upstream | Purpose |
|---|---|---|
| `GET /health` | chat (:8080) | liveness `{status: "ok"}` |
| `POST /chat` | chat (:8080) | one chat message → reply |
| `POST /estimate` | mock (:8081) now; KP later | mock canned body when `mode: "mock"` |

No versioned prefix in MVP. **Removed:** `POST /chat/miss/{miss_id}/form_sent`.

## `POST /chat` (chat process)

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
- `miss_id` — only with `feedback_form` (for client `sessionStorage` → `/lead.html` prefill). **No** EU callback after the lead is submitted.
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

## `POST /estimate` (mock upstream — S3a)

Served by a **separate** process (`scripts/mock_estimate/`, default port 8081). The chat FastAPI process must **not** implement this route. Swapping the upstream to a real KP service must not redeploy chat.

### Request
```json
{"mode": "mock", "tz_text": "…", "session_id": "…"}
```
| Field | Required | Notes |
|---|---|---|
| `mode` | yes for MVP | Must be `"mock"`. Other modes → `400` `{error:"unsupported_mode"}` until real KP exists |
| `tz_text` | no | Optional free text (widget may send a short stub). Mock **ignores** content for the canned body; may enforce a max length (default 4000) → `413` `{error:"too_long"}` |
| `session_id` | no | Ignored by mock; reserved for future KP |

`mode` is a **request mode**, not a response `status` mixed with future `pending` / `rejected`.

### Response 200 (canned)
```json
{
  "mode": "mock",
  "message": "Оценка ТЗ сейчас в демо-режиме: реальное коммерческое предложение появится позже. Опишите задачу в заявке — обсудим сроки и бюджет.",
  "cta": {"path": "/lead.html", "label": "Оставить заявку"}
}
```
- Immediate JSON; **no** LLM, **no** SSE in MVP.
- Do not invent `price_band` / `kp_html` / streaming events here — those are **later additive** shapes for real KP (historical D-020/D-021 deferred).
- Client-facing payloads must not mention fl.ru / analog order database (D-007).

### Errors (mock)
| `error` | HTTP | When |
|---|---|---|
| `unsupported_mode` | 400 | missing / not `"mock"` |
| `invalid` | 400 | malformed JSON / wrong types |
| `too_long` | 413 | `tz_text` over cap |
| `limit` | 429 | daily estimate cap for this client (default 1; `MOCK_ESTIMATE_LIMIT_PER_DAY`, `0` = unlimited) |
| `error` | 500 | unexpected / forced mock failure; optional `message` with the exception text |

Error JSON is `{error, message?}`. No stack traces. Client IP is hashed in memory only and never logged.

CORS: same policy as chat for browser calls (allow `Origin` = prod `site_origin`).

### Disable
Stop the mock process / compose service. Chat remains up; `/estimate*` may 502 via Caddy — acceptable for ops.

## CORS and origin (D-028, D-032; S3a owner lock)
- **dev:** `cors_origins: ["*"]`, no credentials, servers bound to 127.0.0.1.
- **prod:** `site_origin` required non-empty (fail fast) — primary canonical `https://www.agents-lab.ru`. Effective CORS allowlist **must include both**:
  - `https://www.agents-lab.ru`
  - `https://agents-lab.ru`
  Implementation: prod `cors_origins` list carries both URLs; chat `Settings.cors_origins` returns that list (not a single-origin collapse). Mock estimate mirrors the same allowlist. Methods `GET, POST, OPTIONS`; header `Content-Type`.
- Temporary posture: browser → EU directly; post-launch may add RU proxy / service token (not S3a).

## Logging
- uvicorn access log **off** (`--no-access-log`).
- Chat own access middleware: `{ts, method, route template, status, duration_ms}` — no query string, no body, no IP, no IP hash, no headers.
- Mock: metadata-only stderr/log lines (method, path, status, duration) — never `tz_text`, never IP.
- Chat turn metadata → `assistant.md` §Metadata log. User text only in the KB-miss **miss** log (`assistant.md`); **no** `form_sent` lines.

## Success check
- TestClient (mocked LLM): every chat error code and HTTP status; size errors not counted; limit counting + `chat_left`; session reuse / expiry; `action` / `miss_id` without any `form_sent` route (404 or absent); CORS dev vs prod (`OPTIONS`); redaction server-side; logs without message text and without IPv4/IPv6 strings.
- Mock: `mode: mock` → canned 200; bad mode → 400; process stoppable independently of chat.
- Prod smoke: HTTPS `/health`, `/chat` from www origin, `/estimate` canned; DNS/TLS ok.

## Open points
- Real KP streaming / `pending` / `rejected` / clarification (post-S3a / external KP).
- RU reverse-proxy + service token (D-032 revisit).
- Whether apex `https://agents-lab.ru` joins CORS allowlist (owner Q4).
