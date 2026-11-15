# Stack research 2026 (Stage 2a, part 1)

Status: draft for owner review · Date: 2026-11-02 · Role: @Coder  
Contracts: `estimate_pipeline.md` §Stack, `project_profile.md`, `scoring.md` catalog keys  
Companion draft: `config/estimator/stack_catalog.yaml`

## 1. Principles

1. **Proportional, not perfect.** Prefer the simplest option that meets stated load / PD / latency / accuracy. Heavy options only behind explicit profile conditions.
2. **Python / TypeScript only** (gate). Other languages named as a hard client requirement → `constraint` (profile gate), not a catalog stack option.
3. **Ordinary PD → RU cloud** (`ru_cloud`). Sensitive / biometrics / explicit on-prem → on-prem; GPU only when `deployment = on_prem_gpu` (never for `load_level = tiny`).
4. **RAG trap.** Client asks for «RAG / векторная база» on a `tiny` corpus → in-prompt context, verdict `alternative` (no vector DB).
5. **Orchestration default = none / simple pipeline.** LangGraph only for branching / multi-agent with durable state. CrewAI / AutoGen named by client → usually `alternative` toward LangGraph or plain code.
6. **Interface default = Jinja2 (+ HTMX if needed).** React / Next.js (TypeScript) only for `rich_spa` / rich-UI signals.

## 2. Owner cases (public portfolio evidence)

Sources: `/work/portfolio/cases/*.html` (public case pages; no client PD). Profile fields are inferred from published facts for catalog calibration — not eval labels.

| Owner case | Inferred profile (sketch) | Stack actually used |
|---|---|---|
| Catalog agent | matching + tool_calling; interactive; tiny→medium load; no rich UI | Python, FastAPI, Jinja2, OpenAI-compatible / Qwen, tool calling, SQLAlchemy, SQLite (Postgres path ready), rapidfuzz, Docker, Caddy |
| Medical OCR | document_processing; `pd_level=sensitive`; on-prem; accuracy high | Python, EasyOCR + Tesseract + Surya, local LLM (HuggingFace), OpenCV, FastAPI |
| Meeting transcriber | speech_to_text + summarization; on-prem optional; CPU-first | Python, FastAPI, Jinja2, ffmpeg, Silero VAD, WeSpeaker, ONNX, **GigaAM**, rubert-tiny2, Qwen / LLM API, Docker |
| RAG legal | qa_over_docs; medium corpus; cloud or local LLM | Python, **LlamaIndex**, **Qdrant**, OpenAI / Yandex Cloud / local LLM, FastAPI, Docker, PostgreSQL, OCR |
| Reviews analytics | text_classification / summarization; batch; dashboard | Python, FastAPI, LLM, BERTopic, K-Means / DBSCAN, Docker, PostgreSQL |
| Telegram bot (chat memory) | faq / qa over chat; messenger | Python, **aiogram**, OpenAI API, pgvector, PostgreSQL, Speech-to-Text |
| Wine scanner | image_recognition; interactive mobile web | Python, FastAPI, Jinja2, YOLO, SigLIP2 / DINOv2, ONNX Runtime, OCR, LLM API, PostgreSQL + **pgvector**, Docker, Caddy |

**Takeaways for the catalog:** FastAPI + Docker everywhere; Jinja2 for non-SPA UIs; LlamaIndex+Qdrant for real corpora; pgvector when Postgres already holds domain data; GigaAM preferred over Whisper for RU on-prem ASR; classic NLP (BERTopic / fuzzy / embeddings) sits beside LLM, not instead of FastAPI.

## 3. Per block kind — options

Columns: **option** · **fits when** · **not when** · **status 2026** · **sources**

### 3.1 `input_channel`

| Option (`stack_key`) | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `fastapi_webhook` (HTTP / webhook) | `http_webhook`; any load; cloud / RU / on-prem | N/A default ingress | FastAPI actively maintained; ASGI default for this shop | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/), owner cases |
| `aiogram_telegram` | `telegram_bot` | Prefer MAX/VK when those are the only channels | aiogram 3.31 (Bot API 10.3), MIT, healthy | [github.com/aiogram/aiogram](https://github.com/aiogram/aiogram), [pypi.org/project/aiogram](https://pypi.org/project/aiogram/) |
| `max_bot_http` | `max_bot`; RU audience | Outside RF residency / no MAX org verification | Official Bot API `platform-api2.max.ru`; HTTPS webhook port 443; OpenAPI schema; bots for RF residents | [dev.max.ru/docs-api](https://dev.max.ru/docs-api), [github.com/max-messenger/api-schema](https://github.com/max-messenger/api-schema) |
| `vk_callback_bot` | `vk_bot` | Need VK Teams (different SDK) vs community Callback/Long Poll | Official community bots (Callback / Long Poll); VK Teams → `mailru-im-bot` | [dev.vk.com bots](https://dev.vk.com/ru/api/bots/getting-started), [github.com/mail-ru-im/bot-python](https://github.com/mail-ru-im/bot-python) |
| `whatsapp_cloud_api` | `whatsapp` | Personal WhatsApp; no Business account | Meta Cloud API; Python SDKs (e.g. waba-sdk); template / opt-in rules apply | [developers.facebook.com WhatsApp](https://developers.facebook.com/docs/whatsapp), [pypi.org/project/waba-sdk](https://pypi.org/project/waba-sdk/) |
| `email_imap_smtp` | `email_imap` | High realtime dialog (use messenger / voice) | stdlib + IMAP/SMTP; RU mail OK | RFC practice; owner lead-handler pattern |
| `site_widget_fastapi` | `site_widget`; interactive chat on site | Rich SPA product UI (then TypeScript SPA hosts the widget) | FastAPI SSE/WS + vanilla/TS widget (this repo pattern) | portfolio_sell S1 widget |
| `voice_sip_asterisk` | `voice_sip`; telephony ingress | Batch file STT only | SIP + Asterisk/FreeSWITCH bridge → STT; heavy ops | Common telephony stacks |
| `site_parsing_httpx` | `site_parsing`; few sites; batch | Anti-bot war / JS-heavy SPA at scale without Playwright approval | httpx + selectolax/BS4; Playwright only with owner ✅ | tooling.mdc (Playwright needs ✅) |

### 3.2 `understanding`

| Option | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `sklearn_classic` | `classify_*` + `rules_clarity=clear` + labeled or simple keywords; tiny/medium load | Fuzzy rules, no labels, critical accuracy without eval | scikit-learn maintained | sklearn docs |
| `rubert_tiny_classify` | RU classify; need low latency / local / cost; some labels | Zero labels and fuzzy domain → start with LLM | cointegrated/rubert-tiny2; fine-tune / ONNX common | [HF rubert-tiny2](https://huggingface.co/cointegrated/rubert-tiny2) |
| `llm_api_classify` | Fuzzy rules; few labels; either/or with classic | High QPS cost without caching; sensitive PD → RU/local model | OpenAI-compatible APIs | owner catalog-agent classifier path |
| `llm_api_extract` | `extract_fields`, `llm_generation` | Structured PDF tables better via OCR+rules first | Tool/JSON mode stable across providers | — |
| `tesseract_ocr` | `ocr_printed`; clean scans; CPU; archival formats | Photos, handwriting, complex tables alone | Tesseract 5.5.x, Apache-2.0 | [textdet OCR 2026](https://textdet.com/guides/open-source-ocr) |
| `paddleocr` | Printed / scene / multilingual; tables via PP-Structure | Want zero DL deps for clean scans only | PaddleOCR 3.7 / PP-OCRv6, Apache-2.0, active 2026 | [paddleocr.dev/compare](https://paddleocr.dev/compare) |
| `easyocr_surya` | Owner medical path; handwriting / layout | EasyOCR last release 2024 (maintenance risk); Surya weights licence check | EasyOCR stagnant; Surya 0.22 (2026) OpenRAIL weights | same OCR guides; medical-ocr case |
| `cloud_ocr` | Cloud / `ru_cloud`; ordinary PD OK | Sensitive PD / on-prem required | Yandex Vision / similar RU cloud | Yandex Cloud docs |
| `vlm_document` | Hard layouts + understanding in one pass; accuracy high | Tiny budget / CPU-only tiny load | Document VLMs; GPU often | 2026 OCR/VLM surveys |
| `gigaam_asr` | `stt_*`; RU; on-prem / CPU preferred | Need many non-RU languages first | GigaAM v3 open; beats Whisper on RU CPU | [GigaAM eval](https://github.com/salute-developers/GigaAM), Habr 2026 |
| `faster_whisper` | Multilingual STT; GPU available | RU-only CPU realtime (prefer GigaAM) | faster-whisper maintained | SYSTRAN/faster-whisper |
| `yandex_speechkit` / `salute_speech` | `ru_cloud` / cloud ASR; diarization as service | Sensitive PD off-cloud | RU cloud ASR APIs | SpeechKit / SaluteSpeech docs; Habr ASR 2026 |
| `yolo_onnx` | `vision`; detect/crop; edge/CPU via ONNX | Open-vocab «what is this» without labels → VLM | YOLO family + ONNX; **Ultralytics AGPL** — prefer MIT/Apache forks or paid licence for closed source | wine-scanner; [LibreYOLO](https://github.com/Libre-YOLO/libreyolo) |
| `opencv_pipeline` | Classic CV pre/post; tracking glue | End-to-end recognition alone | OpenCV maintained | opencv.org |
| `vlm_vision` | Open-vocab / hard cases; accuracy high | Every-frame realtime at tiny hardware | Qwen-VL / Florence-class; API or local GPU | wine-scanner fallback pattern |
| `cv_finetune_manual` | `cv_finetune` (manual hours) | First MVP without domain labels | Training loop + dataset | owner wine SigLIP fine-tune |

### 3.3 `agent_logic`

| Option | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `plain_pipeline` | `linear`; tool_calling with fixed steps | Client insists on multi-agent framework for a linear flow | Plain Python + LLM tool calls | architect.md proportionality; catalog-agent |
| `branching_code` | `branching`; dialog FSM in code / aiogram FSM | Need durable multi-day graph with HITL checkpoints | Code + FSM | aiogram FSM |
| `langgraph` | `dialog_memory` / `multi_agent` with cycles, checkpointing, HITL | Linear FAQ / single tool call | Production choice for durable graphs 2026 | [LangGraph vs CrewAI 2026](https://dev.to/heuai/langgraph-vs-crewai-vs-autogen-architectural-comparison-for-production-ai-agents-151j) |
| `crewai_prototype` | Client names CrewAI; fast role demo | Production durable control → prefer LangGraph / plain | Active; good for prototypes | same comparison |
| `autogen_avoid` | — | New builds (maintenance mode since 2025; successor = Microsoft Agent Framework) | Maintenance | same sources |

### 3.4 `knowledge`

| Option | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `in_prompt_context` | `retrieval_size` / corpus `tiny` (RAG trap) | Hundreds of docs / pages | Always available | stage_2a D-RAG; architect.md |
| `simple_index_pgvector` | `small`; already on PostgreSQL; embeddings search | Distributed vector scale / heavy hybrid | pgvector HNSW; fine for modest corpora | wine-scanner; LlamaIndex+pgvector guides |
| `llamaindex_qdrant` | `medium` / `large` / `very_large`; hybrid BM25+dense | Tiny corpus | LlamaIndex + Qdrant hybrid production pattern | [LlamaIndex Qdrant hybrid](https://developers.llamaindex.ai/python/framework/integrations/vector_stores/qdrant_hybrid/), rag-legal case |
| `bm25_only` | Keyword-heavy legal/codes; sparse enough | Semantic paraphrase queries alone | BM25 via Qdrant sparse / rank_bm25 | Qdrant BM25 docs |
| `corpus_ingest_parsers` | `corpus_ingestion`; pdf/docx/scans | — | pypdf / python-docx + OCR path | rag-legal |
| `corpus_sync_jobs` | `corpus_sync` periodic/live | Static tiny FAQ | Cron / queue workers | — |

### 3.5 `matching`

| Option | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `rules_rapidfuzz` | Catalog / SKU / fuzzy names; clear attributes | Open-ended advice without a catalog | rapidfuzz + SQL filters | catalog-agent |
| `rules_sql` | Structured filters in DB | Unstructured NL only | SQLAlchemy / SQL | catalog-agent |
| `embedding_match` | Semantic near-duplicates / analogs | Exact SKU match | embeddings + pgvector/Qdrant | wine-scanner |

### 3.6 `integrations`

| Option | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `sheets_gspread` / `excel_openpyxl` | sheets / excel | — | Mature Python libs | — |
| `bitrix24_rest` / `amocrm_api` | Named CRM | Undocumented legacy only (add reason) | Official REST | vendor docs |
| `google_calendar_api` | google_calendar | — | Google API Python | — |
| `onec_http_exchange` | `1c` via HTTP/file exchange | Deep 1C native (out of language gate if required in-1C) | REST / CSV exchange stays in scope | project_profile gate note |
| `telephony_ami_sip` | telephony | — | AMI/ARI / provider API | — |
| `httpx_custom_api` | custom_api | — | httpx | — |
| `marketplace_api` | marketplaces | — | Per-marketplace OpenAPI | — |
| `aiogram_send` / `smtp_send` | telegram_send / email_send | — | Same as input libs | — |

### 3.7 `output_channel`

| Option | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `text_reply_channel` | text_reply | — | Channel SDK | — |
| `report_pdf_excel` | document_pdf_excel | Interactive rich editor (UI block) | WeasyPrint/ReportLab / openpyxl | — |
| `crm_writeback` | crm_write | — | CRM REST | — |
| `smtp_send` | email_send | — | SMTP | — |
| `tts_silero_or_cloud` | tts_voice; RU | Realtime voice bot without streaming path | Silero TTS local; SpeechKit/SaluteSpeech cloud | Silero / Yandex / Sber docs |

### 3.8 `ui`

| Option | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `ui_none` | `none` / API-only | — | — | — |
| `jinja_admin` | `simple_admin` | Rich client logic | Jinja2 + FastAPI | meeting / wine / catalog demos |
| `jinja_htmx` | `web_app_roles` / light `dashboard` | Heavy client editors | FastAPI + Jinja2 + HTMX 2026 common for admin | [FastAPI+HTMX guides](https://blakecrosley.com/guides/fastapi-htmx) |
| `charts_server` | `dashboard` without rich SPA | Drag-drop builders | Server charts (Chart.js via templates) | reviews-analytics style |
| `react_next_ts` | `rich_spa` + rich_ui_signals | Simple admin / forms | React / Next.js TypeScript | stage_2a decision 5 / UI gate |

### 3.9 `quality` (code-added)

| Option | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `eval_dataset_pytest` | accuracy high/critical | — | pytest + golden sets | tooling |
| `multi_model_crosscheck` | accuracy critical | Standard tier | Second provider/model vote | — |
| `hitl_review_queue` | accuracy critical + human_reviews signal | — | Admin queue Jinja/HTMX | — |

### 3.10 `pd_measures` (code-added)

| Option | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `pd_mask_ru_cloud` | pd_ordinary → ru_cloud | Sensitive | RU cloud + masking / contracts | D-029 / profile |
| `pd_onprem_encrypt` | pd_sensitive | — | On-prem, encryption at rest, no foreign LLM | medical-ocr |
| `biometrics_manual` | biometrics item | Auto-estimate hours | Manual review flag | scoring.md |

### 3.11 `deployment` (code-added)

| Option | Fits when | Not when | Status | Sources |
|---|---|---|---|---|
| `docker_compose_vps` | default docker_vps | inside_client_system only | Docker Compose on VPS; Caddy | all owner cases |
| `client_server_install` | client_server / on_prem_* | — | Install docs + systemd/compose | — |
| `gpu_server_vllm` | `on_prem_gpu` only | tiny load | vLLM for multi-user GPU; llama.cpp for single-user/CPU GGUF | [vLLM](https://github.com/vllm-project/vllm), Red Hat llama.cpp vs vLLM 2026 |
| `monitoring_basic` | load high / accuracy critical | tiny hobby | Uptime + logs + basic metrics (Prometheus/Grafana or host panel) | — |

## 4. Cross-cutting choices

### 4.1 LLM access

| Mode | Fits when | Not when |
|---|---|---|
| `cloud` (OpenAI-compatible: OpenAI, Qwen, DeepSeek, …) | `deployment=cloud`; no PD / PD none | ordinary/sensitive PD without DPA path |
| `ru_cloud` (YandexGPT, GigaChat, Yandex Cloud endpoints) | `pd_level=ordinary` or `deploy_explicit=ru_only` | Foreign-only model mandate with sensitive PD |
| `local_llamacpp` | on-prem; tiny/medium concurrency; CPU/GPU GGUF | High concurrent load |
| `local_vllm` | `on_prem_gpu`; multi-user serving | Tiny load (overkill) |

Open weights useful in RU contour: Qwen family, YandexGPT-5-Lite-8B, GigaChat open MoE checkpoints (verify licence per model).

### 4.2 Orchestration

`none` / plain pipeline → linear & tool_calling fixed graphs.  
Simple branching → code / FSM.  
LangGraph → dialog_memory, multi_agent, HITL.  
Client «LangChain / CrewAI / AutoGen» → see `client_tech` verdicts (usually alternative to proportional stack).

### 4.3 Retrieval

in-prompt → tiny; simple index / pgvector → small + existing Postgres; LlamaIndex + Qdrant (+ BM25 hybrid) → medium+.

### 4.4 Classic NLP vs LLM classification

Clear rules + labels → sklearn / rubert-tiny («либо» LLM). Fuzzy / unlabeled → LLM API. High volume RU after labels exist → distill to rubert-tiny.

### 4.5 Interfaces

Bot frameworks (aiogram / MAX HTTP / VK). HTML Jinja2 ± HTMX vs React/Next TypeScript SPA (rich only).

### 4.6 Storage

SQLite → demos / tiny. PostgreSQL → default production. pgvector optional. Qdrant when retrieval is a product surface. Object storage for blobs as needed (not a scoring item).

## 5. Mismatches: reference `architect.md` vs 2026 practice

Reference: `/work/ai_price_count/src/agents/prompts/architect.md`.

| Reference prompt | 2026 practice / this catalog |
|---|---|
| Example stack «CrewAI + LiteLLM» for agents | Prefer **plain tool-calling** or **LangGraph** for production; CrewAI OK for prototype; AutoGen → avoid new builds |
| «Qdrant + LlamaIndex» as the default vector example | Keep for medium+; **explicitly forbid** as default for tiny (RAG trap) — prompt already says don’t overuse vectors |
| «HTML templates for simple UI» | Still correct; add **HTMX** as middle ground; React only with rich signals (reference KP often jumped to React/Vue too early — root cause of S2a) |
| Node/Express as peer of FastAPI | **Out of gate** unless TypeScript is the client-required language for the app; integrations via API remain OK |
| Web search to refresh libraries | Kept as future drift job; S2a catalog is frozen after owner ✅ |

## 6. Open questions for the owner

1. **MAX bot:** default to raw HTTPS client against official API (no mature aiogram-equivalent), or prefer a specific community SDK if you already use one?
2. **Ultralytics YOLO licence (AGPL):** for commercial closed-source deliveries, default to ONNX export from a permissive fork (LibreYOLO / RF-DETR) or always budget Ultralytics Enterprise?
3. **EasyOCR in medical case:** keep as catalog option (familiar) or mark legacy and prefer PaddleOCR / Tesseract + VLM for new estimates?
4. **GigaAM vs SpeechKit:** for `ru_cloud` STT, prefer cloud API (SpeechKit/SaluteSpeech) or still offer GigaAM on a RU VM as first option?
5. **WhatsApp:** confirm we estimate Cloud API only (no on-prem WhatsApp Gateway) unless ТЗ says otherwise.
6. **React vs Next.js:** for `rich_spa`, is **Next.js (TypeScript)** the preferred default, or Vite + React SPA?
7. **Monitoring pack:** is «Caddy + docker logs + Uptime Kuma» enough for `monitoring_basic`, or always Prometheus/Grafana when `load_level=high`?
8. **Client says LangChain:** accept as thin LLM wrapper (`accept`) or always `alternative` → «OpenAI-compatible client + plain pipeline»?

---

Review priority for owner: (1) GPU / on-prem conditioned options, (2) RU-cloud services (MAX, SpeechKit, YandexGPT/GigaChat), (3) interface stacks (Jinja/HTMX vs React).
