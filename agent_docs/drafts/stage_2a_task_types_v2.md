# Task types v4 — 6 work types + 4 gates (10 total)

Status: DRAFT for owner ✅ (2026-11-09). Supersedes v3. Goal: split by **stack**, not by topic. Perfectly even categories are impossible; the rule is «one dominant skeleton per type», the rest are blocks / work items.

## Why v3 `automation` was split

v3 merged everything «agentic» into one type (~48 of 107 tasks ≥30k). Manual pass over those 48 descriptions (≥30k, old labels action / multi_step / document / info_extraction):

| New type | ~n | Stack skeleton |
|---|---:|---|
| `data_pipeline` | 15 | batch: parse / OCR / LLM extract → Excel / Docx / report / API write |
| `agent` | 10 | autonomous multi-step: tool calling / LangGraph, outbound actions |
| `assistant_bot` (dialog part) | 9 | messenger / widget + scenario / LLM + CRM / calendar / sheets |
| `assistant_bot` (knowledge part) | 4 | messenger / widget + RAG |
| `voice` | 2 | phone robot, call control |
| `content_generation` | 2 | gate |
| `scam_illegal` | 1–2 | gate (mass accounts; multi-account AI outreach is borderline) |
| `unclear` | 4 | gate (vacancies without a task, «нужны ИИ-агенты», prompt consulting) |
| `no_ai` | 1 | gate (set up a ChatGPT project for me) |

## Split rule (who drives the process)

1. A person talks to the system in a chat (client or employee), the system answers, runs a scenario, books, writes a lead → **`assistant_bot`**.
2. Input = documents / data / a stream, output = documents / data / a report; no dialog (a chat may only be the upload / delivery channel) → **`data_pipeline`**.
3. The system acts **on its own** for the company over many steps: writes / calls third parties, works in a browser / CRM / email, orchestrates tools → **`agent`**.

Tie-breaks: outbound actions to third parties → `agent`; the result is a file / table → `data_pipeline`; the answer goes to the person in the chat → `assistant_bot`.

## Work types (we estimate)

### 1. `assistant_bot` — бот / ассистент в диалоге (~15 + v3 knowledge_assistant)
Merged: faq_bot, qa_over_docs, dialog matching («подбери похожее»), sales / booking / qualification bots. Knowledge base vs CRM scenario = blocks, not a separate type.
Examples: cosmetics consultant over a SKU base in Telegram; hotel admin helper over instructions; lead-qualifying bot with a questionnaire and booking into a calendar; equipment-selection bot on a marketplace; SaaS for connecting AI bots to client channels.

### 2. `data_pipeline` — обработка документов и данных (~15 + 2 ex-tabular)
Merged: document_processing, info_extraction, summarization_reporting, «tabular» plan / fact reports.
Examples: email → Google Sheet + flagging problem emails; supplier quotes in any format → one Excel; estimate from design documents; contracts by template; listings + photos → 40-parameter table; product cards on a marketplace from an Excel; daily plan / fact report from CRM data; news digest from a list of sites.

### 3. `agent` — автономный агент действий (~10)
Merged: action_agent (autonomous part), multi_step_agent. Complexity (one tool vs an orchestrator of several agents) = `functions_count` / `multi_agent` item.
Examples: SDR agent finding and «warming» B2B clients by email / messengers; supplier sourcing agent requesting invoices and picking the best three; assistant checking sites and emailing recommendations; corporate agent managing calendar / mail / documents; marketplace store «virtual employee»; digital-office orchestrator.

### 4. `text_analysis` — массовый разбор текста (~11, to recheck)
Merged: text_classification, batch matching_search.
Examples: review moderation; ticket routing; resume ↔ vacancy matching; catalog dedup.
Note: matching (9) was never reviewed manually; part may move to `assistant_bot` / `data_pipeline`. If it stays < 5 after recheck → fold into `data_pipeline`.

### 5. `voice` — голос (~5 + 2 from automation)
Merged: voice_bot, speech_to_text, call_analytics. Live vs recordings = `latency_tier`.
Examples: robot call center calling leads and booking; call control for managers; meeting minutes from audio.

### 6. `vision` — зрение и видеоаналитика (~13 before removing generation)
Merged: image_recognition, face_identification, video_analytics. Few, diverse orders → `manual_review` candidate (later).
Examples: unique persons per day from camera archives; PPE / zone detection; price estimate of a product from a photo (if vision is the core).

## Gates (no price; fixed reply + lead form)

### 7. `content_generation`
Content farms, articles / posts / auto-posting, content agents, video / image generation.

### 8. `no_ai`
No AI; AI «для галочки» (thin wrapper over the OpenAI API, «set up a ChatGPT project»); **real tabular ML** — recommender systems, time-series forecasting, scoring models — not our profile.

### 9. `unclear`
AI mentioned, task not formulated (vacancies without a task, «нужны ИИ-агенты для автоматизации»). Owner reply: «Мы занимаемся ИИ-автоматизацией, но из вашего описания не понятно, чем мы можем помочь…». May share the reply text with `no_ai`.

### 10. `scam_illegal` — скам / незаконное / неэтичное
Mass account registration, multi-account outreach / spam, fake reviews, password / account theft, bypassing blocks / antifraud / captchas, scraping personal data. Not necessarily illegal — «we don't take it, so no estimate». Reply: «Такие задачи мы не берём.»
Needs explicit signals in the profile prompt (old classifier never set it).

## Tabular ML — what was actually there (2 tasks ≥30k)

Both are plan / fact reporting bots, not ML: (1) a bot takes an evening report from a service master (Excel / photo / text), compares it with the plan in Google Sheets, returns a dashboard and a stock «traffic light»; the client explicitly says «deep AI analytics not needed». (2) a dance school bot pulls CRM data daily, compares with norms, sends a «plan / fact / not done» report and reminders. → `data_pipeline`. Real recsys / forecasting → `no_ai`.

## Mapping old → new

| Old | New |
|---|---|
| faq_bot, qa_over_docs | assistant_bot |
| action_agent | assistant_bot / agent / data_pipeline by the split rule |
| multi_step_agent | agent |
| document_processing, info_extraction, summarization_reporting | data_pipeline |
| text_classification, matching_search | text_analysis (dialog search → assistant_bot) |
| voice_bot, speech_to_text, call_analytics | voice |
| image_recognition, face_identification, video_analytics | vision (generation → content_generation) |
| text_generation | content_generation (in-product text → secondary) |
| tabular_ml | data_pipeline (reports) / no_ai (recsys, forecasting, scoring) |
| other_ai | unclear |

## Later: filters inside types
Several `assistant_bot` tasks are almost no-AI (booking / warming bots on FSM) → a «light AI» flag or a no_ai check inside the type.
