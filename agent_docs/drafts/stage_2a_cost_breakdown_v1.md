# Cost breakdown v1 — 5 projects, full stack + hours per work unit

Status: DRAFT for owner review (2026-11-11). Goal: see **what the sum is made of**, derive rules; rates / coefficients are tuned later.

## 0. Conventions (owner decisions 2026-11-11)

- Hours = **effective hours** (agents write code), per work unit. Later mapped to catalog `base × coefficients`.
- **Org part** (pre-contract agreement + setup / access + deploy + handover) is never below **15 h**; billed at a **lower rate** (seed 1000 ₽/h). Dev part at 1500 ₽/h. «Flat» = everything at 1500 for comparison.
- **Basic checks** only (smoke + a small set of real examples). Full eval and tuning on live data → separate **pilot operation** contract (we fix errors fast during 2–4 weeks of operation).
- **Fixes** after acceptance = 10 % of dev.
- Complex projects → **MVP first** (core flow, 1 channel, 1 integration) + phase 2 list.
- **Calendar**: (dev without fixes + setup / deploy / handover) × 1.2 buffer / 3 h per day; pre-contract and fixes are outside the term.
- Runtime costs (LLM tokens, telephony minutes, ASR / TTS) are the client's operating costs, a separate line in the КП, not our price.
- Freelance reference = `budget_max` / `timeline_max_days` from the base; ratio band 0.5–1.1. Large budgets (≥ 500k) are treated as weak evidence.

## 1. Summary

| # | Project | Type / tier | Hours (org + dev) | Price mixed / flat | Freelance | Price ratio | Days / ratio |
|---|---|---|---|---|---|---:|---|
| S1 | Mailbox → Google Sheet + flag problem emails | documents_pipeline / S | 15 + 20 = 35 | 45k / 52.5k | 35k, 15 d | 1.29 | 11 d / 0.72 |
| S2 | Contracts by templates + Excel calculations | documents_pipeline / S | 15 + 25 = 40 | 52.5k / 60k | 40k, 14 d | 1.31 | 13 d / 0.91 |
| M1 | Cosmetics consultant bot over the product base | chat_bot / M | 18 + 40 = 58 | 78k / 87k | 150k, 35 d | 0.52 | 18 d / 0.53 |
| L1 | Supplier sourcing agent (MVP) | agent / L | 22 + 77 = 99 | 137.5k / 148.5k | 450k, 60 d | 0.31 | 33 d / 0.55 |
| XL1 | Robot call center for dozens of studios (MVP) | voice_bot / L, 3 hard nodes | 30 + 114 = 144 | 201k / 216k | 850k, 60 d | 0.24 | 49 d / 0.81 |

Phase 2 (not in the price): L1 +40–60 h → ~200–230k (ratio ~0.5); XL1 +80–120 h → ~330–380k (ratio ~0.4–0.45).

## 2. S1 — Mailbox → Google Sheet + flag problem emails (300–400 emails / day)

Classification: text × documents → `documents_pipeline`. Tags: source email (stated); operation classify (4 classes: negative, our mistake, broken agreements, other — stated) + extract (~8 columns, default); output table (stated: Google Sheets); quality digital; volume medium (stated); PD ordinary (client contacts); accuracy standard (a person reads the flags). Hard nodes: 0.

Stack:

| Layer | Choice | Why |
|---|---|---|
| Input | IMAP poller every 5–10 min (imap-tools), Message-ID dedup, state in SQLite | simple, no mail-server changes |
| Preprocess | email parser + html → text; attachments ignored (MVP) | not required by the ТЗ |
| PD | mask phones / emails / names before the LLM | PD ordinary |
| Understanding | one LLM call: class + fields, JSON schema; RU model (YandexGPT / GigaChat) or a foreign one after masking | 400 / day is cheap; one call = less code |
| Output | Google Sheets API (gspread, service account), row colour by class | named by the client; note: cross-border PD → Яндекс Таблицы as an alternative |
| Ops | Docker on VPS, cron loop, Telegram alert on failure | minimal monitoring |

Hours:

| Part | Work | h |
|---|---|---:|
| org | pre-contract: «problem email» criteria, columns, access | 6 |
| org | setup: repo, mail app password, Google service account | 3 |
| dev | IMAP ingest + parsing + dedup + state | 4 |
| dev | PD masking | 2 |
| dev | LLM classify + extract: prompt, schema, 4 classes | 5 |
| dev | Sheets writer + highlighting | 3 |
| dev | basic checks: 30–50 real emails labelled by the client | 4 |
| org | deploy + cron + alert | 3 |
| org | handover: instruction + call | 3 |
| dev | fixes 10 % | 2 |
| | **org 15 + dev 20 = 35** | |

## 3. S2 — Contracts by templates + Excel economics (margin, summaries, reports)

Classification: text × documents → `documents_pipeline`, flag **`simpler_possible`**: filling templates and calculations do not need AI; the LLM only parses free-form requests into fields. Interface not stated → default Telegram bot. Hard nodes: 0.

Stack:

| Layer | Choice | Why |
|---|---|---|
| Input | Telegram bot: free-text request / deal Excel upload | default interface |
| Understanding | LLM: request text → contract field schema (JSON) | the only AI part |
| Logic | calculations in pandas / openpyxl by the client's formulas | deterministic, no LLM |
| Output | docxtpl (Jinja inside Word, keeps formatting) → .docx; Excel summaries | requirement «сохранить оформление» |
| Ops | Docker, template storage folder | minimal |

Hours:

| Part | Work | h |
|---|---|---:|
| org | pre-contract: templates, field list, formulas | 6 |
| org | setup | 3 |
| dev | template markup (3 templates by default) | 4 |
| dev | LLM parse request → fields | 4 |
| dev | calculations module | 5 |
| dev | Excel reports / summaries | 3 |
| dev | Telegram bot interface | 4 |
| dev | basic checks: 10 real cases | 3 |
| org | deploy | 2 |
| org | handover | 4 |
| dev | fixes 10 % | 2 |
| | **org 15 + dev 25 = 40** | |

## 4. M1 — Cosmetics consultant bot in Telegram over the shop base

ТЗ: answers about ingredients, selection by skin type, delivery terms, based on the shop's knowledge base.
Classification: text × dialog → `chat_bot`. Tags: channel telegram; knowledge kb_small (catalog ~hundreds of SKU + FAQ; default); scenario free_qa + light selection (asks skin type / budget); actions: product links (no cart in MVP); memory session; PD ordinary (skin problems / allergies may approach health data → question). Hard nodes: 0.

Stack:

| Layer | Choice | Why |
|---|---|---|
| Channel | aiogram 3 + webhook (FastAPI) | standard |
| Dialog | LLM with history (Postgres), system prompt, guardrails (no medical claims) | consultant tone, legal safety |
| Knowledge | catalog import from the shop feed (YML / CSV) + **structured attributes** (skin type, category, price, key ingredients) tagged once by the LLM; FAQ docs (delivery, returns) | pure vector RAG answers «подбери под тип кожи» poorly |
| Retrieval | hybrid: attribute filter + vector search over descriptions (pgvector) | precision on selection + free questions |
| Sync | daily feed re-import | catalog changes |
| Ops | Docker, conversation logs for review | quality control |

Hours:

| Part | Work | h |
|---|---|---:|
| org | pre-contract: catalog source, tone, forbidden topics | 8 |
| org | setup | 3 |
| dev | bot + dialog engine + history | 6 |
| dev | catalog import + attribute normalization (LLM tagging of SKUs) | 8 |
| dev | FAQ ingest | 2 |
| dev | hybrid retrieval | 6 |
| dev | selection logic (clarifying questions) | 4 |
| dev | answer style, guardrails, product links | 3 |
| dev | daily sync | 2 |
| dev | basic checks: 30–40 typical questions | 5 |
| org | deploy + monitoring | 3 |
| org | handover | 4 |
| dev | fixes 10 % | 4 |
| | **org 18 + dev 40 = 58** | |

## 5. L1 — Supplier sourcing agent (MVP)

ТЗ: builds a supplier base (metal, electronics, …), requests invoices per the spec from several companies, asks for missing data, picks the best three, sends them to the manager, integrates with the CRM (Megaplan), tracks deliveries. Detailed ТЗ is in an attachment (not available) → defaults.
Classification: text × agent → `agent`. Tags: steps 4–7; outbound email to third parties; long_running (waiting for replies); autonomy checkpoints (manager approves the top 3 — default); integration Megaplan (documented REST); invoices pdf / xlsx (+ scans fallback). Hard nodes: 2 (outbound to third parties; long-running email threads). → MVP + variants.

MVP scope: one material category per run, sourcing → requests → replies → comparison → approval → CRM. **Phase 2:** delivery tracking, several categories in parallel, supplier base management UI.

Stack:

| Layer | Choice | Why |
|---|---|---|
| Trigger | manager command in Telegram (request + spec) | simple start |
| Orchestrator | own tool-calling loop over the LLM with function calling; stop rules; no LangGraph (single agent) | less framework, enough control |
| LLM | strong model for agent steps (GigaChat Max / YandexGPT Pro, or a foreign one: business contacts of legal entities, masking of person names) | agent reliability vs PD trade-off — owner / client decision |
| State | Postgres state machine per request: sourcing → requested → reminded → received → compared → approved; scheduler for reminders | multi-day process |
| Tools | web search API (Yandex Search / Serper) + page fetch (httpx + readability); SMTP / IMAP on a dedicated domain (SPF / DKIM / DMARC); thread matching by Message-ID / References; invoices: pdfplumber / openpyxl, OCR fallback; deterministic top-3 scoring (price, terms, delivery) + LLM for non-standard terms; Megaplan API; Telegram approve buttons | each tool = separate, testable code |
| Ops | Docker, audit log of agent actions, alerts | explain «why the agent did this» |

Hours:

| Part | Work | h |
|---|---|---:|
| org | pre-contract: process map, criteria, letter templates, CRM access | 10 |
| org | setup | 4 |
| dev | state machine + scheduler + reminders | 8 |
| dev | orchestrator: tool loop, stop rules, retries | 8 |
| dev | tool: supplier search | 6 |
| dev | tool: email sending + domain setup | 4 |
| dev | tool: inbox reading + thread matching | 6 |
| dev | tool: invoice parsing (pdf / xlsx / OCR fallback) | 8 |
| dev | tool: comparison, top 3 | 5 |
| dev | tool: Megaplan | 6 |
| dev | tool: manager approvals in Telegram | 5 |
| dev | follow-up letters for missing data | 3 |
| dev | audit log + simple report | 3 |
| dev | basic checks: 2–3 end-to-end runs on test suppliers + 20 invoices | 8 |
| org | deploy + monitoring + alerts | 4 |
| org | handover | 4 |
| dev | fixes 10 % | 7 |
| | **org 22 + dev 77 = 99** | |

## 6. XL1 — Robot call center for dozens of studios (MVP)

ТЗ: leads come in, the robot calls, writes to messengers, several attempts, consults, picks a convenient location, books a procedure. Dozens of locations across Russia.
Classification: voice × dialog → `voice_bot`, outbound. Tags: scenario branching; extra channel messengers (1 in MVP); knowledge faq (services, locations); action booking (system unknown → likely YCLIENTS / Altegio for studios, question); lines 10+ (scale H); PD ordinary (if procedures are medical → sensitive, question); call consent (leads left a request → callback consent in the form, check). Hard nodes: 3 (realtime voice, outbound at scale, scale H) → MVP + variants + «нужен разбор».

MVP scope: one scenario (greeting → qualification → consultation → location → slot → confirmation), one booking system, one messenger, retries with time windows. **Phase 2:** all messengers, several scenarios / A-B scripts, analytics dashboard, call scoring.

Stack variants:
1. **Voice platform** (Voximplant-type: numbers, SIP, built-in ASR / TTS, scenarios in JS / TS) + our LLM backend — recommended for the MVP.
2. Own stack: Asterisk / FreeSWITCH + SIP trunk + SpeechKit streaming STT / TTS + LLM — more control, more latency work.
3. Ready robot SaaS + our integration — cheapest, least flexible.

Stack (variant 1):

| Layer | Choice | Why |
|---|---|---|
| Telephony | voice platform: numbers, outbound calls, recording | fastest path to stable calls |
| STT / TTS | platform-built-in RU engines (SpeechKit / SaluteSpeech) | quality on Russian, streaming |
| Dialog | LLM backend (FastAPI) with streaming; fast model (Lite class) + strict prompt; dialog state per call | ~1 s answer budget |
| Entities | normalization of dates, times, names, phones, addresses | voice errors are concentrated here |
| Knowledge | services / locations / prices in the prompt + location lookup by city | dozens of points, small data |
| Booking | booking system API: free slots, create a booking, multi-location | core action |
| Dialer | lead webhook → call queue, retry policy, time windows per **time zone**, concurrency limit | dozens of locations across Russia |
| Messenger | one channel: «не дозвонились», confirmation, reminder | stated |
| Ops | records + transcripts storage, status back to the CRM, failure alerts | control and PD |

Hours:

| Part | Work | h |
|---|---|---:|
| org | pre-contract: scripts, objections, booking rules, consent | 12 |
| org | setup + platform config (numbers, trunk) | 8 |
| dev | lead intake + dialer + retries + time zones | 10 |
| dev | voice handling: VAD, barge-in, silence, repeats, answering-machine detection | 20 |
| dev | LLM scenario + state + objections | 16 |
| dev | entity normalization (dates / times / names / phones) | 6 |
| dev | services / locations knowledge | 4 |
| dev | booking integration, multi-location | 10 |
| dev | messenger follow-up | 6 |
| dev | records + transcripts + CRM status | 6 |
| dev | latency tuning + tests on real calls | 16 |
| dev | basic checks: 30–50 scripted test calls | 10 |
| org | deploy + monitoring | 5 |
| org | handover | 5 |
| dev | fixes 10 % | 10 |
| | **org 30 + dev 114 = 144** | |

Runtime costs (client): telephony minutes + ASR / TTS per minute + LLM tokens — noticeable at dozens of locations, must be a separate line.

## 7. Rules derived

1. **Org part by tier:** S 15–18 h, M 18–24 h, L 22–35 h (more stakeholders, legal / consent, platform setup). Lower rate.
2. **Implied floor:** S org 15 h × 1000 + minimal dev ~20 h × 1500 ≈ **45k** → raise `min_project_price` from 30k to ~45k (owner decision); 10k bots are simply out.
3. **Basic checks** ≈ 10–15 % of dev, min 3 h, max ~10 h; anything more → pilot operation (separate contract, e.g. 2–4 weeks × 8–15 h / week by tier).
4. **Realtime voice = fixed heavy core** (~36 h: voice handling 20 + real-call tuning 16) regardless of the scenario size; outbound adds dialer + time zones (~10 h).
5. **Agents: each tool = 4–8 h of real code**, plus a state machine (~8 h) once the process is multi-day; outbound email adds deliverability (~4 h).
6. **Chat bots over a catalog:** structured attributes + hybrid retrieval (not pure vector RAG) — catalog normalization ~8 h is the main item.
7. **Documents:** template filling and calculations = no AI → `simpler_possible` flag; the LLM part is small (4–5 h).
8. **MVP rule:** tier L or ≥ 2 hard nodes → price the MVP + list phase 2 with a rough range; never price the «everything» version blind.
9. **Freelance reference:** for S tasks we land ~1.3× above `budget_max` by design (org floor); M ≈ in band; L / XL 0.25–0.3 for MVP and ~0.4–0.5 with phase 2 — large freelance budgets are not trusted.
10. **Runtime costs** always as a separate line (LLM, telephony, ASR / TTS).
