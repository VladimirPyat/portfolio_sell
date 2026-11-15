# Work units v1 — stack layers + elementary works per type

Status: DRAFT for owner ✅ (2026-11-10). Builds on `stage_2a_classification_v5.md` (types, tags). Goal now: the **right decomposition** (stack per layer + elementary works). Hours below are estimates / placeholders (`seed` = current catalog value or owner anchor), scaled by coefficients (`k_agent` etc.) as now; coefficients are tuned later.

## 1. Unit model

Every elementary work = one **unit** in a global catalog (shared by all types):

```
key, title_ru, layer, stack (options), kind: fixed | scalable,
scale_param (if scalable), default (minimal MVP), anchors [(n, hours)], when (tag rule)
```

- **fixed** — one block of work, does not depend on volume (project skeleton, Telegram channel, Docker deploy).
- **scalable** — hours grow with a counted parameter (rules, tools, fields, classes, branches, sites, cameras). Not stated in the ТЗ → `default`; stated → scale by the curve.
- **Curve = anchors, interpolated in log-log** (power law between points). Owner anchors for the eval set of agent rules: 2 → 12 h, 6 → 20 h, 20 → 40 h. They fit one power law `h ≈ 8.4 · n^0.52` (≈ square root: twice the rules → ×1.43 hours). Seed shape for every scalable unit until we have better data: same exponent, own base.
- Ranges in the ТЗ («5–10 полей») → hours range.
- Hours never come from the LLM.

## 2. How units are chosen

1. **Template** of the type → skeleton units (always).
2. **Tag rules** → add / remove units, set scale params (`when: {tag: value}`).
3. **Common units** (every estimate) → skeleton, deploy, PD, docs.
4. **No rule matched**:
   - known type, a tag value without a rule → LLM may add **≤ 2 units from the catalog** (flag `llm_extra`);
   - **free category** (`free`: AI is there, no type fits) → LLM composes **≤ 8 units from the catalog**; if nothing fits it may invent a `custom_unit {title_ru, size: S | M | L}` with fixed hours per size (S ≈ 11 / M 16 / L ≈ 28, square-root rule). Flags `llm_composed` + `manual_review`. Review in real runs.

## 3. Common units (every type)

| Key | What | Stack | Kind | Scale param / default |
|---|---|---|---|---|
| `project_skeleton` | repo, config, logging, secrets, LLM client with retries | Python 3.12, FastAPI / worker, pydantic | fixed | — |
| `llm_task` | one LLM operation: prompt + structured output + repair + versioning | OpenAI-compatible API, json mode | scalable | `n_llm_tasks` / 1 |
| `eval_set` | test examples + check run + fixes per rule | pytest + golden set | scalable | `n_rules` (type-specific, §4) / 5; anchors 2→12, 6→20, 20→40 |
| `deploy_<variant>` | cloud / ru_cloud / on_prem / gpu | Docker Compose; GPU only by rule | fixed per variant | — |
| `monitoring` | logs, health, alerts; scale tier H → queue / workers | structured logs, healthcheck | fixed (+ scale tier) | — |
| `pd_measures_<level>` | ordinary / sensitive | masking, RU contour | fixed per level | — |
| `admin_ui_<variant>` | simple admin / web app with roles | FastAPI + simple frontend / SPA | scalable | `n_screens` / 3 |
| `handover` | instructions, launch, handover call | Markdown | fixed | — |
| `channel_<x>` | telegram / max / vk / whatsapp / widget / email_imap / api_webhook / upload | aiogram, IMAP, FastAPI | fixed each; 2nd+ channel cheaper (shared core) | — |
| `integration_<x>` | amo / b24 / 1c / sheets / calendar / marketplace / payments / custom_api / client_db | httpx clients | scalable | `n_methods` / 2; kind documented / undocumented / legacy → add |

`n_rules` per type: agent → tools / rules; chat_bot → scenario branches + knowledge topics; documents_pipeline → fields + classes + check rules; voice_bot → branches; speech_analytics → checklist criteria; image_analysis → classes; video_stream → events.

## 4. Per-type layers and units

Layers: **Input → Understanding → Logic → Knowledge → Output / Actions → Ops**.

### 4.1 `chat_bot` (text × dialog)

| Layer | Unit | When | Kind / param (default) |
|---|---|---|---|
| Input | `channel_*` | named channels (default telegram) | fixed |
| Logic | `dialog_engine` — LLM dialog, history, system prompt, fallback | always | fixed |
| Logic | `scenario_form` — questionnaire, validation | scenario = form | scalable `n_questions` (5) |
| Logic | `scenario_branching` — state machine / branches | scenario = branching | scalable `n_branches` (3) |
| Knowledge | `kb_in_prompt` — small FAQ in context | knowledge = faq | fixed |
| Knowledge | `kb_ingest` — loaders per format, chunking | knowledge ≥ kb_small | scalable `n_formats` (1) |
| Knowledge | `kb_retrieval` — vector store, retrieval tuning | knowledge ≥ kb_small | fixed (variant small / large) |
| Knowledge | `kb_sync` | updates periodic / live | fixed per tier |
| Actions | `action_lead_to_crm` / `action_booking` / `action_payment` / `action_order_status` / `action_handoff` | named actions | fixed each (+ integration unit) |
| Logic | `memory_long_term` | memory = long_term | fixed |
| Ops | `eval_set` | always | `n_rules` = branches + topics |

Stack skeleton: aiogram / widget → FastAPI → LLM API (+ pgvector / Qdrant if RAG) → integrations.

### 4.2 `documents_pipeline` (text × documents)

| Layer | Unit | When | Kind / param (default) |
|---|---|---|---|
| Input | `source_upload` / `source_email` / `source_drive` / `source_crm_export` | named source (default upload) | fixed |
| Input | `source_parsing` | sites_parsing | scalable `n_sites` (1) |
| Input | `doc_convert` — pdf / docx / xlsx / html → text | always | scalable `n_formats` (1) |
| Understanding | `ocr_printed` / `ocr_handwritten` / `ocr_tables` | input_quality ≠ digital | fixed per variant |
| Understanding | `llm_extract` | operation extract | scalable `n_fields` (10) × `doc_types` (1) |
| Understanding | `llm_classify` | operation classify | scalable `n_classes` (5) |
| Logic | `match_records` / `dedup` | operation match | scalable `n_criteria` (5) |
| Logic | `check_rules` | operation check_rules | scalable `n_rules` (5) |
| Output | `out_table` (Sheets / Excel) / `out_doc_template` / `out_report` / `out_crm_api` | named outputs (default table) | fixed; templates scalable `n_templates` (1) |
| Logic | `human_review_queue` | accuracy ≥ high | fixed |
| Ops | `batch_runner` — schedule, queue, retries, idempotency | always | fixed (+ scale tier) |
| Ops | `eval_set` | always | `n_rules` = fields + classes + check rules |

Stack skeleton: source → converters (pdfplumber / python-docx / openpyxl) → OCR (Tesseract / PaddleOCR / cloud) → LLM extract (json schema) → writer (Sheets API / openpyxl / docxtpl) → cron / queue.

### 4.3 `agent` (any × agent)

| Layer | Unit | When | Kind / param (default) |
|---|---|---|---|
| Input | `trigger_*` — schedule / incoming email / CRM event / chat command | named (default schedule) | fixed |
| Logic | `orchestrator` — tool-calling loop, planning, stop rules | always | fixed (variant single / multi_agent) |
| Logic | `tool_wrapper` — each tool: wrapper, description, errors, retries | always | scalable `n_tools` (3) |
| Logic | `multi_agent_roles` | multi_agent | scalable `n_agents` (2) |
| Logic | `state_store` — long-running state, follow-ups, scheduler | long_running | fixed |
| Logic | `approval_checkpoints` — human approves in Telegram / admin | autonomy = checkpoints / approve_each | fixed |
| Actions | `browser_automation` | browser | scalable `n_sites` (1) |
| Actions | `outbound_email` / `outbound_messengers` / `outbound_calls` | outbound | fixed each (calls → voice units) |
| Ops | `action_audit_log` — what the agent did and why | always | fixed |
| Ops | `eval_set` | always | `n_rules` = tools / rules (owner anchors) |

Stack skeleton: trigger → orchestrator (tool calling; LangGraph only for multi-agent / long state) → tools (httpx / Playwright / SMTP) → state (Postgres / Redis) → audit log.

### 4.4 `voice_bot` (voice × dialog)

| Layer | Unit | When | Kind / param (default) |
|---|---|---|---|
| Input | `telephony_cloud_pbx` / `telephony_sip` / `web_voice` | telephony tag (default cloud_pbx) | fixed per variant |
| Understanding | `stt_streaming` | always | fixed |
| Output | `tts` | always | fixed |
| Logic | `turn_taking` — barge-in, silence, latency tuning | always | fixed |
| Logic | `scenario_form` / `scenario_branching` | scenario | scalable (as chat_bot) |
| Actions | `outbound_dialer` — campaigns, retries, schedule | direction outbound / both | fixed |
| Output | `call_record_store` — recordings + transcripts | always | fixed |
| Ops | `concurrency_scaling` | lines 3+ | fixed per scale tier |
| Ops | `eval_set` | always | `n_rules` = branches |

Stack skeleton: PBX / SIP (Asterisk / cloud PBX API) → streaming STT (SpeechKit / SaluteSpeech / Whisper) → LLM dialog → TTS → CRM.

### 4.5 `speech_analytics` (voice × documents)

| Layer | Unit | When | Kind / param (default) |
|---|---|---|---|
| Input | `recordings_source` — PBX API / CRM / upload | always | fixed |
| Understanding | `stt_batch` | always | fixed |
| Understanding | `diarization` | diarization (default yes for calls) | fixed |
| Understanding | `llm_summary` | output summary | fixed |
| Understanding | `llm_checklist_score` | output checklist_score | scalable `n_criteria` (10) |
| Output | `out_crm_fields` / `out_report` | named | fixed (+ `n_fields`) |
| Ops | `batch_runner` | always | fixed (+ scale by audio h / day) |
| Ops | `eval_set` | always | `n_rules` = criteria |

### 4.6 `image_analysis` (vision × documents)

| Layer | Unit | When | Kind / param (default) |
|---|---|---|---|
| Input | `image_source` | always | fixed |
| Understanding | `vlm_prompt` | model_kind = vlm_prompt (default) | scalable `n_classes` (5) |
| Understanding | `pretrained_detector` | model_kind = pretrained | fixed |
| Understanding | `custom_training` + `labeling` | model_kind = custom | **manual** (`manual_review`) |
| Understanding | `preprocess` — resize, quality filters | image_quality ≠ clean | fixed |
| Output | `out_labels` / `out_measurements` / `out_table` / `out_report` | named | fixed |
| Ops | `eval_set` | always | `n_rules` = classes |

### 4.7 `video_stream` (vision × stream; always `manual_review`)

| Layer | Unit | When | Kind / param (default) |
|---|---|---|---|
| Input | `ingest_rtsp` / `ingest_archive` | live / archive (default archive) | scalable `n_cameras` (2) |
| Understanding | `detector_tracker` | always | fixed |
| Understanding | `identification_faces` / `identification_plates` | identification | fixed + `pd_measures_sensitive` (biometrics) |
| Logic | `event_rules` | always | scalable `n_events` (3) |
| Output | `alerts` / `out_report` | named | fixed |
| Ops | `deploy_gpu` | live or cameras 5+ | fixed |
| Ops | `eval_set` | always | `n_rules` = events |

## 5. What scales (summary)

**Simplification (owner 2026-11-10): one rule for every scalable unit** — square root around the unit default: `h(n) = base · (n / n_default)^0.5`, where `base` = hours at the default volume. Only `base` and `n_default` differ per unit; the per-unit exponents below are ignored until data says otherwise. Check against the owner anchors (default 6 → 20 h): 2 → 11.5 h, 20 → 36.5 h.

| Param | Units | Default | Scaling |
|---|---|---|---|
| `n_rules` | eval_set | 5 | owner anchors 2→12, 6→20, 20→40 |
| `n_tools` | tool_wrapper | 3 | seed power ≈ 0.5–0.7 (each tool is real code) |
| `n_fields` × `doc_types` | llm_extract | 10 × 1 | seed power ≈ 0.5 on fields; doc types ≈ 0.7 |
| `n_classes` | llm_classify, vlm_prompt | 5 | seed ≈ 0.5 |
| `n_criteria` | checklist_score, match_records | 10 / 5 | seed ≈ 0.5 |
| `n_branches` / `n_questions` | scenario_* | 3 / 5 | seed ≈ 0.6 |
| `n_sites` | source_parsing, browser_automation | 1 | seed ≈ 0.8 (each site its own markup) |
| `n_methods` | integration_* | 2 | seed ≈ 0.6 |
| `n_cameras` | ingest_* | 2 | seed ≈ 0.3 (mostly infra) |
| `n_formats` | doc_convert, kb_ingest | 1 | seed ≈ 0.6 |
| `n_screens` | admin_ui_* | 3 | seed ≈ 0.8 |
| volume / scale tier | batch_runner, monitoring, concurrency, deploy | low | step by tier, not a curve |

## 6. Owner decisions (2026-11-10)

1. Catalog hours are **estimates**, not measured hours. Scaling stays via coefficients (`k_agent` and others, named later). ✅
2. `custom_unit` follows the same square-root rule around M = 16 h: **S ≈ 11 h** (half the scope), **M = 16 h**, **L ≈ 28 h** (three times the scope). Expected to fire mostly on training / eval data, rarely in real use. ✅
3. Unit lists per type (§3–§4) — owner review pending.

## 7. Implementation after ✅ (S2a continuation)

1. `config/pricing/units.yaml` (global catalog with anchors) + `config/estimator/types.yaml` (templates + tag rules).
2. Profile prompt v2: gate, modality, mode, tags (closed lists).
3. Code composer (template + rules + defaults → units) replaces the blocks / items LLM steps; `free` / `llm_extra` step with caps.
4. Scoring: anchor interpolation; tiers; assumptions → sensitivity questions.
5. Offline tests per type; re-profile the eval sample; band per type × tier.
