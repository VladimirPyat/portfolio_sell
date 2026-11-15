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
| `estimate_pipeline.md` | estimator → pricing → proposal; composer mainline; rewrite Simplified A; EST2 must-fix; Config SSOT; KP fill outside; modules+kp_slots this wave | REFINED in stage 2a_v2 estimator rewrite Phase B instructions |
| `project_profile.md` | ТЗ ↔ profile: gates + modality×mode types + tags (v5); rewrite amended: domain derive + strict LLM DTO (EST2-001/005); prompt/schema adapt | REFINED in stage 2a_v2 estimator rewrite Phase A amended |
| `scoring.md` | units ↔ pricing: R1–R4 / org rates, √ scale, risk reserve, KP term/price only; unique unit keys; policy in config | REFINED in stage 2a_v2 |
| `kp_document.md` | EstimateResult ↔ KpDocument JSON + deterministic plain-text render (HTML → S2b) | REFINED in stage 2a_v2 (new) |

Not drafted: `notify` — deferred (D-024; optional lead-ID ping from `lead_form` after S0.3). Bitrix24 removed from MVP (D-027).
