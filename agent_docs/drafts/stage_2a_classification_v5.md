# Classification v5 — gate → modality × mode → tags → tier

Status: DRAFT for owner ✅ (2026-11-10). Supersedes `stage_2a_task_types_v2.md` (v4). Single purpose: a **predictable estimate** (stack + hours). Categories only pick the stack skeleton; tags pick work items and volumes; tiers explain complexity / scale in the КП and the calibration report.

## 0. Pipeline shape (proposal)

1. **LLM extracts** gate, modality, mode, tags — closed vocabularies + evidence (as `ProfileFacts` now).
2. **Code builds** the estimate: type template (skeleton items) + tag rules (add / remove items, volumes) + defaults for unknown tags.
3. **No free LLM item picking.** The current `estimate_blocks` / `estimate_items` steps are where the «kitchen sink» comes from. They go away; at most an optional «extras» step with a hard cap, if we keep one at all.
4. Unknown tag → historical eval: **default** (§5); live dialog: **question**, ranked by price effect (existing sensitivity).

## 1. Gates (before classification; no price)

| Gate | Criteria |
|---|---|
| `content_generation` | articles / posts / auto-posting, content agents, image / video generation |
| `no_ai` | no AI; AI «для галочки» (thin wrapper over the OpenAI API, «set up a ChatGPT project»); real tabular ML (recsys, time-series forecasting, scoring) |
| `unclear` | AI mentioned, task not formulated (vacancy without a task, «нужны ИИ-агенты») → owner reply «опишите задачу чётче» |
| `scam_illegal` | mass registrations, multi-account outreach / spam, fake reviews, password / account theft, bypassing blocks / antifraud / captchas, scraping personal data |
| `stack_not_supported` | development explicitly required in a language other than Python / TypeScript (existing rule) |

## 2. Level 1 — modality (what comes in)

`text` (incl. documents, tables, web pages) · `voice` · `vision` (photo, video).
Multimodal = primary modality + `extra_modalities[]` (e.g. a text bot that accepts voice messages → `text` + `[voice]`, adds an STT item, not a new type).

## 3. Level 2 — mode (how it is processed)

| Mode | Criteria | Latency (derived, not asked) |
|---|---|---|
| `dialog` | a person talks to the system; each reply is part of a conversation | text → interactive; voice → realtime_voice |
| `documents` | documents / records processed without a conversation, not in real time (batch, by schedule, on arrival) | batch / near_batch |
| `agent` | several intermediate stages with decisions: plan → tool calls → check → next step; often outbound actions to third parties or in external systems without a person approving each step | interactive / batch |
| `stream` | continuous real-time stream (cameras, live monitoring) | realtime_vision |

Tie-breaks: chat is only the upload / delivery channel → `documents`. The system writes / calls third parties or runs a chain of ≥ 3 tool steps on its own → `agent`. The answer goes to the person in the conversation → `dialog`.

## 4. Types (modality × mode) and tags

7 work types + 5 gates. Pseudo-cells collapse: voice × agent → `voice_bot` (outbound tag); vision × dialog → `chat_bot` + `extra_modalities: [vision]`.

Common tags (all types; most exist in the profile already):

| Tag | Values | Default (history) | Question (live) | Drives |
|---|---|---|---|---|
| `channels[]` | telegram, max, vk, whatsapp, widget, email, api, upload, sip | only the named ones; none named → 1 by type (telegram / upload / api) | «Где будут пользователи?» | input items |
| `integrations[]` | crm (amo / b24), 1c, sheets, calendar, marketplace, payments, custom_api, client_db | only the named ones | «С какими системами связать?» | integration items |
| `integration_kind` | documented / undocumented / legacy | documented | «Есть ли API и документация?» | add `undocumented_api` / `legacy_system` |
| `ui` | none / simple_admin / web_app | none (messenger / API) | «Нужен ли веб-кабинет?» | UI item |
| `volume` | low / medium / high (thresholds per type, §6) | low | «Сколько в день?» | deployment / queue / load add |
| `accuracy` | standard / high / critical | from signals, else standard | «Цена ошибки?» | test share + adds |
| `pd_level` | none / ordinary / sensitive | from signals | «Какие персональные данные?» | PD item, deployment |
| `deployment` | cloud / ru_cloud / on_prem | from PD + explicit | «Где размещать?» | deployment item |
| `languages` | ru / multi | ru | — | `multilingual` add |

### 4.1 `chat_bot` — text × dialog
Skeleton: channel bot + LLM dialog + deployment.

| Tag | Values | Default | Points |
|---|---|---|---:|
| `knowledge` | none / faq (tiny) / kb_small / kb_large (+ sync) | none; kb mentioned → faq | 0 / 1 / 2 / 3 |
| `scenario` | free_qa / form (linear questionnaire) / branching | free_qa | 0 / 1 / 2 |
| `actions[]` | lead_to_crm, booking, payment, order_status, handoff_operator | only the named ones | +1 per 2 |
| `memory` | session / long_term (client history) | session | 0 / 1 |

Examples: cosmetics consultant over a SKU base; hotel admin helper; lead-qualifying bot with booking; equipment-selection bot.

### 4.2 `documents_pipeline` — text × documents (absorbs text_analysis)
Skeleton: source → (OCR) → LLM operation → output + deployment.

| Tag | Values | Default | Points |
|---|---|---|---:|
| `source[]` | upload, email, sites_parsing, crm_export, folder_drive | the named one; else upload | +1 per extra |
| `input_quality` | digital / scans / handwriting / mixed | digital; «сканы / фото» → scans | 0 / 1 / 2 / 2 |
| `doc_types` | 1 / 2–5 / 6+ | 1 | 0 / 1 / 2 |
| `operation[]` | extract, classify, match, summarize, fill_template, check_rules | the named ones | +1 per extra |
| `schema_size` | ≤ 10 / 11–40 / 40+ fields or classes | ≤ 10 | 0 / 1 / 2 |
| `output[]` | table, doc_template, report, crm_api | table | +1 per extra |

Examples: email → Google Sheet + flagging problem emails; supplier quotes → one Excel; estimate from design documents; contracts by template; listings + photos → 40-parameter table; ticket routing; resume ↔ vacancy matching.

### 4.3 `agent` — any × agent
Skeleton: trigger + orchestrator (tool calling) + tools + state + deployment.

| Tag | Values | Default | Points |
|---|---|---|---:|
| `steps` | 2–3 / 4–7 / 8+ distinct steps or tools | 2–3 | 0 / 1 / 2 |
| `autonomy` | approve_each / checkpoints / autonomous | checkpoints | 0 / 1 / 2 |
| `outbound` | none / email / messengers / calls (third parties) | the named one | 0 / 1 / 1 / 2 |
| `browser` | no / yes (sites without an API) | no | 0 / 2 |
| `multi_agent` | no / yes (several roles) | no | 0 / 2 |
| `long_running` | no / yes (multi-day state, follow-ups) | no | 0 / 1 |

Examples: SDR agent; supplier sourcing agent; site check → recommendation email; corporate agent over calendar / mail / documents; marketplace «virtual employee».

### 4.4 `voice_bot` — voice × dialog
Skeleton: telephony + STT + dialog + TTS + deployment.

| Tag | Values | Default | Points |
|---|---|---|---:|
| `direction` | inbound / outbound / both | inbound | 0 / 1 / 2 |
| `telephony` | cloud_pbx_api / sip_asterisk / none (web voice) | cloud_pbx_api | 0 / 1 / 0 |
| `scenario` | faq / form / branching | form | 0 / 1 / 2 |
| `concurrent_lines` | 1–2 / 3–10 / 10+ | 1–2 | 0 / 1 / 2 (scale) |

### 4.5 `speech_analytics` — voice × documents
Skeleton: recordings source → STT (+ diarization) → LLM analysis → output.

| Tag | Values | Default | Points |
|---|---|---|---:|
| `audio_per_day` | ≤ 10 h / 10–100 h / 100 h+ | ≤ 10 h | scale |
| `diarization` | no / yes | yes for calls | 0 / 1 |
| `output[]` | transcript, summary, checklist_score, crm_fields | summary | +1 per extra |
| `checklist_size` | ≤ 10 / 11–30 / 30+ criteria | ≤ 10 | 0 / 1 / 2 |

### 4.6 `image_analysis` — vision × documents
Skeleton: images source → model (VLM / pretrained / custom) → output.

| Tag | Values | Default | Points |
|---|---|---|---:|
| `model_kind` | vlm_prompt / pretrained_detector / custom_training | vlm_prompt | 0 / 1 / 3 |
| `classes` | ≤ 5 / 6–20 / 20+ | ≤ 5 | 0 / 1 / 2 |
| `image_quality` | clean / field_photos / mixed | field_photos | 0 / 1 / 1 |
| `output[]` | labels, measurements, table, report | labels | +1 per extra |

### 4.7 `video_stream` — vision × stream (+ video archive batch)
Skeleton: RTSP / archive ingest → detector / tracker → events → output + GPU deployment. Always `manual_review` (few, diverse orders).

| Tag | Values | Default | Points |
|---|---|---|---:|
| `cameras` | 1–4 / 5–20 / 20+ | 1–4 | scale |
| `live_or_archive` | archive / live | archive | 0 / 2 |
| `events` | ≤ 3 / 4–10 / 10+ | ≤ 3 | 0 / 1 / 2 |
| `identification` | no / yes (faces / plates) | no | 0 / 2 (+ biometrics PD) |

## 5. Defaults policy (historical eval)

- **Stated wins.** Only what the ТЗ names becomes a channel / integration / action / output.
- **Unknown → minimal reasonable MVP**: the cheapest value consistent with the stated facts (table above).
- Every default is recorded in `assumptions[]` with `source: default` → the КП shows it, sensitivity turns the price-moving ones into questions.
- Calibration risk: minimal defaults may pull history **below** the band (client budgets assume more). If so, calibrate by tier, not by inflating defaults.

## 6. Tiers

**Complexity tier** = sum of type points (+1 per integration beyond the first, +1 `integration_kind` ≠ documented, +1 `accuracy` high / +2 critical, +1 `ui` simple_admin / +2 web_app):
`S` ≤ 2 · `M` 3–5 · `L` 6+.

**Scale tier** (volume): per type thresholds — `chat_bot` dialogs / day ≤ 100 / ≤ 2 000 / more; `documents_pipeline` docs / day ≤ 50 / ≤ 1 000 / more; `speech_analytics` audio h / day; `voice_bot` concurrent lines; `video_stream` cameras.

Use: hours come from items (tags → items → catalog hours, existing scoring). Tiers do **not** add hours directly; they are for the КП («небольшой / средний / крупный проект»), analog lookup (type + tier) and the calibration report (band per type × tier). Scale tier feeds deployment items (queue, workers, monitoring, GPU) and `load_high`.

## 7. Worked examples

| ТЗ (paraphrase) | Type | Tags (stated / default) | Tier |
|---|---|---|---|
| Mailbox 300–400 emails / day → Google Sheet + flag problem emails | documents_pipeline | source email; operation classify + extract; schema ≤ 10 (default); output table; quality digital (default); volume medium | S, scale M |
| Telegram lead bot: questionnaire → Sheets → booking in calendar | chat_bot | channel telegram; scenario form; actions lead_to_crm + booking; knowledge none | S |
| Agent finds suppliers, requests invoices, picks the best 3, reports to the manager, CRM | agent | steps 4–7; outbound email; autonomy checkpoints (default); integrations crm | M |
| Robot call center: calls leads, consults, books into studios (dozens of locations) | voice_bot | direction outbound; scenario branching; integrations crm / calendar; lines 10+ | M, scale H |

## 8. Owner decisions (2026-11-10)

1. `stream` stays a separate mode / type (`video_stream`). ✅
2. Templates + tag rules replace the LLM items step. ✅ Plus a **free category**: if no rule matches, the LLM may compose / invent units (capped, flagged) — see `stage_2a_work_units_v1.md` §2.
3. Defaults «minimal MVP» for history. ✅ Scalable units get a default volume when the ТЗ does not state one; otherwise scale **non-linearly** (owner anchors: eval of agent rules 2 → 12 h, 5–6 → 20 h, 20 → 40 h).
4. Point weights / tier thresholds — seed; scaling coefficients are tuned later. Priority now: correct stack + elementary work units.

## 9. Mapping from v4

assistant_bot → chat_bot · data_pipeline (+ text_analysis) → documents_pipeline · agent → agent · voice → voice_bot / speech_analytics · vision → image_analysis / video_stream · gates unchanged + stack_not_supported.
