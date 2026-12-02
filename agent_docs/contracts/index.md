# Contracts

| Contract | Boundary | Status |
|---|---|---|
| `http_api.md` | landing widget ↔ public EU host: `/chat`, `/health` (chat process); `/estimate` mock upstream (Caddy path split); no `form_sent`; no leads | **REFINED in stage 3a** |
| `kb.md` | `content/` ↔ kb loader / retrieval (tags, keywords, related objections) | REFINED in stage 1 (new) |
| `assistant.md` | api ↔ assistant pipeline: classifier, answerer, templates, sessions, KB-miss log (**no** `form_sent`) | **REFINED in stage 3a** |
| `guard.md` | api ↔ guard: redaction, size caps, IP hash + daily limits, IP source | REFINED in stage 1 |
| `llm_layer.md` | all LLM users ↔ llm; S1 tasks `assistant_classify` / `assistant_answer` | REFINED in stage 1 |
| `content.md` | content files ↔ landing / kb; FAQ + objection format; case `tech_public` / `nda` (proposal); lead-form copy (v1.3) | REFINED in stage 1 |
| `lead_form.md` | landing lead form ↔ RU-hosted lead handler ↔ email sink / spool (D-022…D-027) | REFINED in stage 0.3 |
| `estimate_pipeline.md` | estimator → pricing → proposal (historical / deferred for this repo MVP) | REFINED in stage 2a_v2 estimator rewrite — **SUPERSEDED for MVP exit** |
| `project_profile.md` | ТЗ ↔ profile (historical / deferred) | REFINED in stage 2a_v2 — **SUPERSEDED for MVP exit** |
| `scoring.md` | units ↔ pricing (historical / deferred) | REFINED in stage 2a_v2 — **SUPERSEDED for MVP exit** |
| `kp_document.md` | EstimateResult ↔ KpDocument (historical / deferred) | REFINED in stage 2a_v2 — **SUPERSEDED for MVP exit** |

Not drafted: `notify` — deferred (D-024). Bitrix24 removed from MVP (D-027). Mock estimate HTTP shape lives in `http_api.md` (no separate contract file in S3a).
