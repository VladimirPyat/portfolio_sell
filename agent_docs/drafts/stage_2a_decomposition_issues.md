# Stage 2a — decomposition issues (from eval 20261102T211738Z)

Status: DRAFT notes (Planner/Coder 2026-11-03). Mitigations: `estimator/normalize_items.py` + catalog calibration v2/v3 (+v3b). Offline rescore only (no new LLM eval).

## System (what repeats)

Almost every inflated estimate is the same failure mode: **the LLM treats the catalog as a checklist**. For an uncertain ТЗ it ticks every related key «just in case». Hours add; `k_agent` and rate cannot compensate. Under-band rows are often the opposite: thin composition **or** a huge freelance `budget_max` (0.5–1M ₽) against an honest mid-size build.

| Pattern | Symptom | Rule family |
|---|---|---|
| Kitchen-sink `agent_logic` | `linear`+`branching`+`dialog_memory`+`multi_agent`+`tool_calling` | keep **one** logic style (max rank) + optional `tool_calling` |
| All channels | telegram+MAX+VK+WhatsApp+email+SIP+widget | messenger cap **2**; total input channels **3**; drop messengers on `none_api_batch` / rich web; drop `voice_sip` unless voice context |
| UI without UI | `rich_spa` on messenger/API | drop rich UI unless `interface_final=rich_web_app` (one rich item max) |
| TTS / PDF on vision | image tasks emit `tts_voice`, `document_pdf_excel` | drop TTS unless voice context (SIP or STT+TTS or realtime_voice); drop PDF on messenger/API; output cap **2** |
| Two knowledge sizes | `tiny`+`small` | one size; prefer `retrieval_size` |
| Duplicate STT | `stt_basic`+`stt_diarization` | keep diarization |
| Integration pile-on | 5–7 CRM/API/send keys | cap **3** (prefer CRM / sheets / custom_api) |
| `unmatched_block` (~25% run1) | block planned, 0 valid items | prompt/slice mismatch — keep block in КП as `empty`, 0 h |
| `other_ai` blow-up | every family filled | gate: fewer blocks or early `manual_review` (prompt / rules, not hours) |
| Quality pile-on | eval+crosscheck+HITL on high accuracy | code-added by tier (already); do not LLM-emit quality |
| Freelance floor mismatch | STT/image budgets 3–10k vs min 30k | **segment**, not norms — band share will never hit 60% on those rows; report with `budget_max≥30k` filter |

## What hour tuning alone cannot fix

Item scales help categories that are *slightly* high (faq, text_*, matching, info_extraction → near band after v3). They barely move:

- micro-budget `speech_to_text` / `image_recognition` / `qa_over_docs` (3–10k);
- kitchen-sink `other_ai` / `action_agent` with 15+ items before normalize;
- under-band `face_identification` / `multi_step_agent` / fat `voice_bot` bids — either under-decomposition in that run or reference `budget_max` out of our methodology.

## Mitigations applied

1. **Catalog** calibration v1 → v2 → v3/v3b (asymmetric): cut `site_parsing`, `custom_api`, OCR, vision, webhook; bump `voice_sip` / `tts` / STT / `multi_agent` / `dialog_memory`. `k_agent` stays **0.4**.
2. **Runtime** `normalize_work_items` after step 4 (flags / notes; `items_normalized` in pipeline).
3. **Offline rescore** script: `scripts/estimator/offline_rescore.py` (stored items + current catalog/rates + normalize; no LLM).

### Offline band snapshot (run_no=1, after v3b + normalize)

| Filter | price share in [0.5, 1.1] | median price ratio | days share in | median days |
|---|---|---|---|---|
| all budgets | ~19% | ~1.50 | ~27% | ~1.67 |
| `budget_max ≥ 30k` | ~24% | ~1.28 | ~19% | ~1.43 |
| cal1 stored (before v2/v3) | ~21% | ~2.30 | ~10% | ~2.76 |

Near-band (≥30k): faq, info_extraction, text_generation, tabular_ml, matching. Still high: action_agent, document_processing, video_analytics. Still low: voice_bot, multi_step, face, call_analytics (partly reference bids / thin composition).

## Prompt / rule corrections (applied 2026-11-03)

1. **estimate_blocks_v2 / estimate_items_v2** — «only necessary»; MVP 2–4 blocks; 1–2 items per block; one agent_logic style; channels/integrations only if named in ТЗ. Wired in `config/llm/estimate_*.yaml`.
2. **Band / sample:** `budget_max < min_project_price` (30k) excluded from band share and from new samples (`dev/eval/sample.py`, `report.py`). Micro freelance rows are out of segment.
3. **Selective re-run:** `SAMPLE_IDS=… RUNS=1 scripts/estimator/live_batch.sh eval-subset`.
4. Still open for profile: harden `latency_tier` / `interface_final` for voice (drives normalize voice_context).

## Owner decisions still open

- Accept that micro-budget freelance rows are out of band by design?
- Further bump voice stack vs leave voice_bot under fat bids?
- Prompt hardening now vs wait for S2b?
