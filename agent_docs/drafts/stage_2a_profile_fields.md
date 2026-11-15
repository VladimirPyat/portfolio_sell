# Stage 2a — project profile fields (DRAFT for owner discussion)

Status: SUPERSEDED by `contracts/project_profile.md` (2026-11-01) — kept as discussion history. Was DRAFT v0.2.

Changelog: v0.2 — owner ✅: task-type list (refine after real classification); `ordinary` PD → `ru_cloud`; complexity computed by code; questions only for price-affecting gaps, asked **after** the full estimate (see «Clarification questions»), cap in config (start 30–50); explicit development language other than Python / TypeScript → `out_of_scope`.

## Principle: facts from the LLM, conclusions from code

- The LLM extracts **facts and signals** from the ТЗ into closed lists, each with `confidence` (`stated` | `inferred` | `unknown`) and a short `evidence` quote.
- **Derived fields** (deployment, complexity, accuracy / latency tier, stack, effort) are computed by rules in `config/` from those facts. Where judgment is unavoidable (task type), the LLM chooses only from closed lists; rules may override (e.g. «RAG trap»).
- Every field has a **default** in config used when it is `unknown`; the estimate is always produced.
- Alternatives allowed («либо / либо»): a derived field may hold `options[{value, when}]` — this is a preliminary КП.

## Clarification questions — only what moves the price

1. Full estimate with defaults for every `unknown` / `assumed` value.
2. Price sensitivity by code (no LLM): for each unknown profile field, re-score with its alternative values; for each item volume range, take the hours spread. Impact ≥ `questions.min_price_impact` (config, start 10 % of price) → question (template from config); below → silent default (no question, no КП line). Fields that do not change hours (e.g. RU vs Chinese models) are never asked.
3. `ask_now`: questions sorted by impact, cap `questions.max_per_round` (config, start 30–50), ≤ 1 round → client answers → re-run → final estimate.
4. Still unclear after the round, or `defer_in_kp` → КП block «до начала разработки нужно уточнить: …» with the default used and how the price moves («если X — дороже на ~N %»).

## 0. Gate: is it our profile

| Field | Values | Rule |
|---|---|---|
| `ai_scope` | `ai_core` / `ai_partial` / `no_ai` / `out_of_scope` | `no_ai` (plain site, script, parser without AI) → polite «не наш профиль» + lead form, no price. `ai_partial` → estimate, non-AI parts listed. `out_of_scope` also when the ТЗ **explicitly requires development** in a language other than Python / TypeScript («пишем на C++», «только PHP») — integrating with a client system written in another language via API stays in scope. |
| `simpler_possible` | text note or null | honest «здесь можно без LLM / проще» |

## 1. Task type (mandatory) — replaces «ИИ-ассистент» / «анализ текста»

Multi-select: `primary` + `secondary[]`.

| Family | Task type key | Meaning | Typical base approach |
|---|---|---|---|
| Text | `text_classification` | labels: sentiment, spam, topic, routing | classic NLP / small model; LLM if labels fuzzy («либо / либо») |
| | `info_extraction` | fields / entities from text into structure | LLM structured output; rules if format is fixed |
| | `document_processing` | scans / PDF / DOCX → text → fields | OCR + extraction |
| | `summarization_reporting` | summaries, reports from texts / data | LLM API |
| | `text_generation` | descriptions, posts, reply drafts | LLM API |
| | `qa_over_docs` | answers over a document corpus | depends on `corpus_size` (RAG trap) |
| | `faq_bot` | answers from a small fixed knowledge set, scripted flows | prompt + KB, no vector DB |
| | `action_agent` | bot that does things: booking, CRM updates, tool calls | LLM + tool calling |
| | `multi_step_agent` | orchestration, branching, several agents | LangGraph |
| | `matching_search` | match items / catalog / candidates, recommendations | embeddings or rules + LLM rerank |
| Voice | `speech_to_text` | transcription | cloud ASR / Whisper |
| | `call_analytics` | transcribe + analyse calls | ASR + LLM |
| | `voice_bot` | live voice dialog | realtime ASR/TTS + LLM (hard) |
| Vision | `image_recognition` | classify / detect objects on photos | CV model or VLM |
| | `face_identification` | identify people (biometrics) | special case: PD-sensitive, high complexity |
| | `video_analytics` | streams / recordings, events | CV pipeline, often GPU |
| Data | `tabular_ml` | forecasts, scoring on tables | classic ML |
| Other | `other_ai` | none of the above | manual review flag |

## 2. Complexity (mandatory, computed)

The LLM does not name the level; it fills factors, code scores them → `S` / `M` / `L` / `XL`.

| Factor | Values |
|---|---|
| `functions_count` | `1` / `2_3` / `4_plus` |
| `rules_clarity` | `clear` (labels / format defined) / `fuzzy` / `unknown` |
| `custom_training` | `none` / `fine_tune` / `dataset_labeling` |
| `integrations_count` | from §8 |
| `interface` | from §5 |
| `accuracy_tier`, `latency_tier` | from §6, §7 |
| `pd_level` | from §3 |

## 3. Data and knowledge (mandatory where the task type needs it)

| Field | Values | Why |
|---|---|---|
| `corpus_size` (for `qa_over_docs`, `faq_bot`, `matching_search`) | `tiny` (few files, fits in prompt) / `small` (tens–hundreds docs) / `large` (thousands+) / `unknown` | RAG trap: `tiny` → in-prompt context, no vector DB even if client says «RAG»; `small` → simple retrieval; `large` → LlamaIndex + Qdrant |
| `corpus_updates` | `static` / `periodic` / `live` | sync jobs, indexing |
| `data_formats[]` | `pdf`, `docx`, `scans_images`, `spreadsheets`, `audio`, `video`, `web_pages`, `db` | adds libs / OCR / parsing hours |
| `labeled_data` | `yes` / `no` / `unknown` | accuracy work, eval set |
| `pd_level` | `none` / `ordinary` (names, phones, appointments, orders) / `sensitive` (health, biometrics, minors, finance) / `unknown` | deployment, legal block in КП |
| `pd_signals[]` | `healthcare`, `hr_employees`, `clients_contacts`, `biometrics`, `minors`, `finance_docs`, `call_records` | e.g. «запись к врачу» → `healthcare`; «идентификация сотрудников» → `hr_employees` + `biometrics` |

## 4. Load and deployment (mandatory, derived)

| Field | Values |
|---|---|
| `load_level` | `tiny` (≤ ~100 requests/day) / `medium` (~100–10k/day) / `high` (> ~10k/day or continuous streams) / `unknown` |
| `load_signals[]` | `chain_branches` («сеть автосервисов», филиалы), `call_center`, `all_calls`, `public_site_traffic`, `internal_team`, `single_user` |
| `users_per_day` | number or band if stated |
| `deploy_explicit` | `none` / `on_prem_required` / `ru_only` / `cloud_ok` |
| `deployment` (derived) | `cloud` (default) / `ru_cloud` / `on_prem_cpu` / `on_prem_gpu` |

Draft rules (thresholds in config): explicit requirement wins; `sensitive` PD or `biometrics` → `on_prem` (GPU only if model load needs it); `ordinary` PD → `ru_cloud` (RU LLM providers or masking before a foreign API) — **owner to confirm**; `high` load → offer `on_prem` as an option with payback note; `tiny` load + audio/LLM → API, **never a GPU server** for a few requests a day.

## 5. Interface

| Value | Rule |
|---|---|
| `none_api_batch` | runs on schedule / via API |
| `messenger_bot` | Telegram / MAX / WhatsApp / VK |
| `web_widget` | chat on an existing site |
| `simple_web` | forms, tables, admin on HTML templates |
| `rich_web_app` | SPA (React) — only with signals: many roles, interactive dashboards, editors, heavy client logic |
| `mobile_app` | native / cross-platform |
| `inside_client_system` | embedded into the client's CRM / 1C / portal |

## 6. Accuracy tier (mandatory, derived from domain + action)

| Value | When | Effect |
|---|---|---|
| `standard` | human reads the result; errors cheap (marketing text, FAQ, drafts) | base test hours |
| `high` | result drives business actions (document checks, billing, routing money / orders) | eval set, more test hours, stronger model, human-in-the-loop |
| `critical` | security, access control, legal / medical / financial decisions, identification | large test budget, several models / cross-checks, mandatory human review, warning in КП |

## 7. Latency tier (mandatory, derived)

| Value | When | Effect |
|---|---|---|
| `realtime_voice` | voice dialog: response ≤ ~1 s | streaming ASR / TTS, small / fast models, harder infra |
| `realtime_vision` | video / camera streams, defined by fps (stated or implied «в реальном времени», «поток») | GPU / edge decisions, frame pipeline |
| `interactive` | continuous dialog: median ≤ 3–5 s per turn, occasional slower answers tolerated | fast models, caching, short outputs |
| `streamed_long` | long output without constant dialog (e.g. ТЗ estimate): > 5 s OK with streaming / status | streaming output |
| `near_batch` | minutes acceptable | queues, simple workers |
| `batch` | hours / overnight; accuracy over speed (document analysis) | bigger models, multi-pass checks |

## 8. Optional — added when stated or clearly required

| Field | Values (vocabulary in config) |
|---|---|
| `integrations[]` | `bitrix24`, `amocrm`, `1c`, `telephony`, `messengers`, `email`, `spreadsheets`, `cms_site`, `erp`, `payments`, `custom_api`, `client_db` |
| `client_tech[]` | technologies named by the client + verdict: `accept` / `alternative` (e.g. «RAG» on 5 files → no vector DB) / `constraint` |
| `client_language` | `python` / `js_ts` / `php` / `java` / `csharp` / `cpp` / `1c` / `other` / `none` — explicit requirement to develop in anything but Python / TypeScript → gate `out_of_scope` (`reason: stack_not_supported`); merely mentioned (existing system, API integration) → stays in scope |
| `content_languages` | `ru` / `multi` |

## 9. Stack (mandatory, derived — about «50/50»)

Layers; each holds a value or `options[]` from the config catalog. Not every library — only decisions that change cost or risk.

| Layer | Examples |
|---|---|
| `ai_approach` | `rules_regex`, `classic_nlp_ml`, `llm_api`, `llm_api_ru`, `local_llm`, `asr_api`, `asr_local`, `cv_model`, `vlm` |
| `orchestration` | `none` / `simple_pipeline` / `langgraph` |
| `retrieval` | `none` / `in_prompt` / `simple_index` / `llamaindex_qdrant` |
| `interface_stack` | `aiogram` / `html_templates` / `react` / … |
| `storage` | `files` / `sqlite` / `postgres` / … |
| `infra` | `docker_vps` / `client_server` / `gpu_server` |

Catalog built by owner from own projects, examples and web data; S2a needs «proportional», not perfect. Future: web search proposes current libraries; a big mismatch with the catalog = signal for owner, not an auto change.

## Open questions for owner

1–5 resolved (v0.2 changelog).
6. Load thresholds (§4) and latency bands (§7) — start values, tuned after the sample run?
