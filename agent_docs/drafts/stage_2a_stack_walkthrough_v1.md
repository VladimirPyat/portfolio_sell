# Stack walkthrough v1 — stack modifiers, hard nodes, self-review + 4 tasks

Status: DRAFT for owner review (2026-11-10). Builds on `stage_2a_classification_v5.md` (types, tags) and `stage_2a_work_units_v1.md` (units). Hours are **not** compared here — only whether the stack is adequate.

## 1. Stack = type skeleton × modifiers

Type + tags pick units (what to build). Stack options per unit are then narrowed by **modifiers** (how to build it):

| Modifier | Values | Effect on stack |
|---|---|---|
| `pd_level` | none | any LLM / cloud |
| | ordinary | RU cloud, or a foreign LLM only after masking; storage in RU; cross-border services (Google Sheets etc.) → note + RU alternative |
| | sensitive (health, biometrics, minors, finance) | no foreign APIs; on-prem **or** RU provider in an attested PD contour; alternatives mandatory |
| `latency` | realtime_voice | streaming STT / TTS, fast small LLM, ~1 s answer budget |
| | realtime_vision | GPU, edge / near-camera processing |
| | interactive / batch | no special constraints |
| `deployment` | cloud / ru_cloud / on_prem | on_prem + model inference → GPU sizing; on_prem without models → plain server |
| `scale tier` | L / M / H | H → queue, workers, concurrency (voice: lines), monitoring with alerts |
| `accuracy` | high / critical | human review queue, cross-check, larger eval set |
| `complexity tier` | S / M / L | L → offer phased delivery (MVP first) |

## 2. Hard nodes

A hard node = a place where the stack is expensive, risky or has no single right answer. Count them per estimate:

1. sensitive PD
2. on-prem model inference (GPU)
3. realtime voice
4. realtime vision / live streams
5. custom model training / labelling
6. browser automation on sites without an API
7. outbound contacts to third parties at scale (calls, emails, messages)
8. undocumented / legacy integration
9. accuracy critical
10. scale tier H
11. `free` category / `llm_composed` / `custom_unit`

Conflicts multiply difficulty: **sensitive PD × realtime voice × on-prem** is the classic case (local GPU for streaming STT + LLM + TTS with ~1 s latency).

## 3. Self-review policy (agent is critical of its own result)

| Hard nodes | Agent behaviour | КП |
|---|---|---|
| 0 | normal estimate | standard disclaimer |
| 1 | estimate + risk note on that node | risk section |
| 2 | **2–3 alternative variants** (e.g. fast on a platform / own stack / reduced scope), confidence low | «Варианты реализации» section + stronger disclaimer |
| 3+ or manual units | variants + range only, recommend a call | «Нужен разбор с инженером» banner |

Always: «Окончательную оценку делает человек; она может отличаться от предварительной, особенно для сложных задач.»

## 4. Walkthroughs

### A. Mailbox → Google Sheet + flag problem emails (300–400 / day)

- Gate ok · text × documents → **documents_pipeline**.
- Tags: source email (stated); operation classify (problem / not) + extract (fields: default); output table (stated: Google Sheets); quality digital (default); volume medium (stated); PD ordinary (client emails contain contacts); accuracy standard (a person reads the flagged ones).
- Units: skeleton, `source_email`, `llm_classify`, `llm_extract`, `out_table`, `batch_runner`, `eval_set`, `pd_measures_ordinary`, `deploy_ru_cloud`, monitoring, handover.
- Stack: IMAP poller on a schedule → masking of contacts → LLM (YandexGPT / GigaChat, or a foreign model after masking) → Google Sheets API; cron + retries.
- Self-review: **0 hard nodes**. One note: Google Sheets = cross-border transfer of PD → mention Яндекс Таблицы / Excel on the client's disk as an alternative.
- Verdict: stack adequate, confident.

### B. Supplier sourcing agent (collects suppliers, requests invoices, asks for missing data, picks the best 3, CRM Megaplan, tracks delivery)

- Gate ok · text × agent → **agent**.
- Tags: steps 4–7 (search, email request, read replies, parse invoice, compare, CRM, follow-up); outbound email to third parties (stated); long_running yes (waiting for replies); autonomy checkpoints (default: the manager approves the top 3); integration Megaplan (documented API); invoices pdf / xlsx → secondary documents part.
- Units: trigger, `orchestrator` (single), `tool_wrapper` ×5, `state_store`, `approval_checkpoints`, `outbound_email`, `action_audit_log`, `doc_convert` + `llm_extract` (invoices), `integration_custom_api` (Megaplan), `eval_set` (n = 5 tools), deploy, monitoring, `pd_measures_ordinary`.
- Stack: plain tool-calling loop + state in Postgres (LangGraph not needed — single agent); web search API (Serper / Yandex Search) instead of scraping; dedicated mailbox IMAP / SMTP with SPF / DKIM; matching replies to requests by thread id; pdfplumber / openpyxl + LLM extract.
- Self-review: **2 hard nodes** — outbound emails to third parties (deliverability, spam risk), plus long-running email threads (not a listed node, but a known risk). Supplier search quality is unpredictable.
- Alternatives: (1) phase 1 — the agent drafts requests and compares invoices, the manager sends; phase 2 — full autonomy; (2) full autonomy right away, with limits on the number of emails per day.
- Verdict: stack adequate; variants needed.

### C. Robot call center for dozens of studios (calls incoming leads, writes to messengers, several attempts, consults, picks a location, books a procedure)

- Gate ok (own leads, not cold spam — check consent) · voice × dialog → **voice_bot**, direction outbound.
- Tags: scenario branching; extra channel messengers (outbound messages); knowledge faq (services, locations); action booking; integration booking system (unknown → custom_api default, question); lines 10+ (dozens of locations → scale H); PD ordinary (name, phone; if the procedures are medical → sensitive, question).
- Units: telephony (SIP trunk / cloud PBX with API), `outbound_dialer` (retries, calling hours), `stt_streaming`, `tts`, `turn_taking`, `scenario_branching`, `kb_in_prompt`, `action_booking`, `outbound_messengers`, `call_record_store`, `concurrency_scaling`, integration, `eval_set`, `deploy_ru_cloud`, monitoring, PD.
- Stack options: (a) voice platform (Voximplant etc.) with built-in ASR / TTS — faster, vendor lock-in; (b) own stack: Asterisk / cloud PBX + SpeechKit / SaluteSpeech streaming + fast LLM + TTS — more control, more work on latency.
- Self-review: **3 hard nodes** — realtime voice, outbound contacts at scale, scale H (+ unknown booking integration).
- Alternatives: platform variant / own stack / hybrid (the robot qualifies and books free slots, consultations go to an operator). Range + «нужен разбор».
- Legal note: consent for calls and messages; recordings = PD.

### D. Voice bot for booking a doctor (owner example, synthetic)

- Gate ok · voice × dialog → **voice_bot**, inbound.
- Tags: scenario form (name, phone, specialty, slot); integration clinic MIS (question); PD **sensitive** (health); latency realtime_voice.
- Conflict: sensitive PD × realtime × no foreign APIs → the hardest combination.
- Variants:
  1. **RU providers API** (SpeechKit / SaluteSpeech for STT / TTS + YandexGPT / GigaChat) in an attested PD contour — fastest, good quality; needs the clinic's legal approval and a data-processing agreement.
  2. **On-prem GPU**: streaming STT (faster-whisper / Vosk), local LLM 7–14B (vLLM), Silero TTS — full control; expensive hardware; ~1 s latency is hard to reach; local LLM quality is lower.
  3. **Reduced scope**: the bot does not ask about symptoms / diagnosis, only name, phone, specialty, time → less sensitive data (the specialty itself may still be health data — clinic lawyers decide); cloud with masking becomes possible.
- Self-review: **3 hard nodes** (sensitive PD, realtime voice, on-prem GPU in variant 2) → variants + range + «окончательная оценка после разбора человеком».

## 5. Findings for the rules

1. Stack must be picked **after** modifiers, not by the type alone: the same `voice_bot` gives three different stacks for C and D.
2. Need new tags / questions: `call_consent` (outbound), `procedures_medical` (beauty vs medicine → PD level), `booking_system` (which one, has an API?).
3. Cross-border services named by the client (Google Sheets / Drive / Calendar) with PD ≥ ordinary → automatic note + RU alternative.
4. КП template needs a «Варианты реализации» section (variants with stack differences, no separate prices until the human review) and a hard-node banner.
5. `agent` with outbound emails needs a deliverability unit (mailbox setup, SPF / DKIM, sending limits) — missing in units v1.
