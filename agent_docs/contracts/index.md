# Contracts

| Contract | Boundary | Status |
|---|---|---|
| `http_api.md` | landing widget ↔ backend api; estimate mode flags (Architect note v1.2.1); no leads, no Bitrix hook (v1.3) | REFINED in stage 0 (health-only now) |
| `lead_form.md` | landing lead form ↔ RU-hosted lead handler ↔ email sink / spool (D-022…D-027) | DRAFT (Architect v1.3) — S0.3 |
| `llm_layer.md` | all LLM users ↔ llm | REFINED in stage 0 (Qwen flash/plus via YAML) |
| `guard.md` | api ↔ guard; widget redaction parity | REFINED in stage 0 (PD types frozen) |
| `content.md` | content files ↔ landing / kb; sync SSOT; lead-form copy (v1.3) | REFINED in stage 0 (funnel cases A/B) |
| `estimate_pipeline.md` | estimator → pricing → proposal; mode flags + round cap; analogs by category+tags | DRAFT (Architect v1.2.1; v1.3 CTA note) — S2 (modes for S4 reuse) |

Not drafted: `notify` — deferred (D-024; optional lead-ID ping from `lead_form` after S0.3). Bitrix24 removed from MVP (D-027).
