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
| `estimate_pipeline.md` | estimator → pricing → proposal; mode flags + round cap; analogs by category+tags | DRAFT (Architect v1.2.1; v1.3 CTA note) — S2 (modes for S4 reuse) |

Not drafted: `notify` — deferred (D-024; optional lead-ID ping from `lead_form` after S0.3). Bitrix24 removed from MVP (D-027).
