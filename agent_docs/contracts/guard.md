# Contract: guard (PD redaction, caps, limits)

Status: DRAFT (Architect v1)

## Purpose
Second line of PD protection after the widget, input caps, per-IP daily limits.

## Input
Raw text from a request; client IP; operation (`chat` | `estimate`).

## Output
`{text_redacted, redactions: [{type, count}]}` or a rejection code (`limit_chat`, `limit_estimate`, `too_long`, `empty`).

## Rules
- Placeholder format `[TYPE_REDACTED]` — identical in widget and guard.
- PD types and patterns: one list, mirrored in `tests/fixtures/pd_vectors.json` (input → expected output); both implementations must pass it.
- IP stored only as a hash with a daily rotating salt, in memory; counters reset daily.

## Success check
Vectors pass in Python (tests) and in the widget (method chosen in S1); limit tests.

## Open points
Final PD type list (S0); widget parity check method (S1).
