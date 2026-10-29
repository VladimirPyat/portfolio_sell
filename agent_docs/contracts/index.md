# Contracts

| Contract | Boundary | Status |
|---|---|---|
| `http_api.md` | landing widget ↔ backend api; estimate mode flags (Architect note v1.2.1) | REFINED in stage 0 (health-only now) |
| `llm_layer.md` | all LLM users ↔ llm | REFINED in stage 0 (Qwen flash/plus via YAML) |
| `guard.md` | api ↔ guard; widget redaction parity | REFINED in stage 0 (PD types frozen) |
| `content.md` | content files ↔ landing / kb; sync SSOT | REFINED in stage 0 (funnel cases A/B) |
| `estimate_pipeline.md` | estimator → pricing → proposal; mode flags + round cap; analogs by category+tags | DRAFT (Architect v1.2.1) — S2 (modes for S4 reuse) |

Not yet drafted: Bitrix24 event → notify (depends on Bitrix stage after S0; checklist in `plans/stage_0.md` §6).
