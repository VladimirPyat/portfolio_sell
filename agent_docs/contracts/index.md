# Contracts

| Contract | Boundary | Status |
|---|---|---|
| `http_api.md` | landing widget / lead page ↔ backend api: `/chat`, `/chat/miss/{id}/form_sent`, health; estimate flags (S2); no leads | REFINED in stage 1 |
| `kb.md` | `content/` ↔ kb loader / retrieval (tags, keywords, related objections) | REFINED in stage 1 (new) |
| `assistant.md` | api ↔ assistant pipeline: classifier, answerer, templates, sessions, KB-miss log | REFINED in stage 1 (new) |
| `guard.md` | api ↔ guard: redaction, size caps, IP hash + daily limits, IP source | REFINED in stage 1 |
| `llm_layer.md` | all LLM users ↔ llm; S1 tasks `assistant_classify` / `assistant_answer` | REFINED in stage 1 |
| `content.md` | content files ↔ landing / kb; FAQ + objection format; case `tech_public` / `nda` (proposal); lead-form copy (v1.3) | REFINED in stage 1 |
| `lead_form.md` | landing lead form ↔ RU-hosted lead handler ↔ email sink / spool (D-022…D-027) | REFINED in stage 0.3 |
| `estimate_pipeline.md` | estimator → pricing → proposal; **composer + units** mainline (S2a_v2); legacy blocks/items deprecated; KpDocument + plain-text; EST-001 answer redaction; Phase 1/2 research & clarifications | REFINED in stage 2a_v2 |
| `project_profile.md` | ТЗ ↔ profile: gates + modality×mode types + tags (v5); derived hard nodes / KP mode; defaults; redacted answers | REFINED in stage 2a_v2 |
| `scoring.md` | units ↔ pricing: R1–R4 / org rates, √ scale, risk reserve, KP term/price only; unique unit keys; policy in config | REFINED in stage 2a_v2 |
| `kp_document.md` | EstimateResult ↔ KpDocument JSON + deterministic plain-text render (HTML → S2b) | REFINED in stage 2a_v2 (new) |

Not drafted: `notify` — deferred (D-024; optional lead-ID ping from `lead_form` after S0.3). Bitrix24 removed from MVP (D-027).
