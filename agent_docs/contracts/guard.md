# Contract: guard (PD redaction, caps, limits)

Status: REFINED in stage 1 (Planner 2026-10-31) · was REFINED in stage 0 · DRAFT (Architect v1)

Changelog:
- S0: freeze minimal PD type list; widget JS must mirror placeholders.
- **S1**: in-memory daily-salted IP hash + per-day counters (`chat`, `estimate` hook with `0 = unlimited`); size caps from config; client-IP source pluggable (resolved in `api`, option A — browser → EU API directly); no IP or IP hash in any log; redaction mandatory server-side for every stored or logged text.

## Purpose
Second line of PD protection after the widget, input caps, per-IP daily limits.

## Input
Raw text from a request; client IP string (resolved by `api`); operation (`chat` | `estimate`).

## Output
`{text_redacted, redactions: [{type, count}]}` or a rejection code (`limit_chat`, `limit_estimate`, `too_long`, `empty`).

## Redaction rules
- Placeholder format `[TYPE_REDACTED]` — identical in widget and guard (kept so the owner can see protection fired).
- **PD types (S0 frozen):** `PHONE`, `EMAIL`, `TELEGRAM` (`t.me/…`, `@username`), `NUMERIC_ID` (long digit runs; threshold by vectors).
- Shared vectors: `tests/fixtures/pd_vectors.json`; Python tests + widget stay aligned.
- Server redaction is **mandatory** even if the client already redacted; only redacted text reaches sessions, LLM, and the KB-miss log.
- Known gap (accepted, owner informed): regexes do not catch names, addresses, company names.

## Size caps
`chat.max_message_chars` (1000) after trim; empty after trim → `empty`. Checked before counting.

## Client IP source (resolved in `api`, config `ip.*`)
| `ip.source` | Behaviour |
|---|---|
| `direct` (default, dev) | `request.client.host` |
| `trusted_proxy` (prod behind Caddy, S3) | if the peer is in `ip.trusted_proxies`, take the right-most address of `ip.proxy_header` (`X-Forwarded-For`) that is not a trusted proxy; else the peer address |
| `ru_proxy_hash` | reserved for a later switch (RU host proxies chat and sends a salted hash + shared secret); S1 rejects it at config load |
Missing / unparsable address → a fixed bucket `unknown` (still limited).

## Daily limits
- Key = `sha256(salt ‖ ip)` (hex); `salt = secrets.token_bytes(16)` in memory, regenerated when the local date changes (`limits.day_timezone`, default `Europe/Moscow`); counters cleared at rotation.
- `check_and_count(ip, op)` → `(allowed, left)`; limit per op from config (`chat_limit_per_day` 20; `estimate_limit_per_day` — `0` = unlimited). Every accepted message counts one.
- In memory only, single worker; reset on restart (accepted, D-012).
- Never written to disk, never logged — neither IP nor hash nor salt.

## Success check (S1)
Vectors pass; limit counting / `left` / rotation on date change (injectable clock); `0 = unlimited`; IP source modes incl. spoofed `X-Forwarded-For` from an untrusted peer ignored; `ru_proxy_hash` rejected at load; captured logs contain no IPv4/IPv6 strings and no hash.

## Open points
Widget parity stays HITL + shared vectors (no JS test runner without new deps); exact `NUMERIC_ID` threshold tuned by vectors; RU-proxy mode if the owner switches (needs D-025 change).
