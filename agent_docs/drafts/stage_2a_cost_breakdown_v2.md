# Cost breakdown v2 — rate by complexity class, stages, 5 more projects, assembly

Status: DRAFT for owner review (2026-11-11). Extends `stage_2a_cost_breakdown_v1.md`. Prices are seeds; the final price is always set by the owner. Numbers: `scripts/estimator/stage_pricing_walkthrough.py`.

## 1. Rate per complexity class (per work unit, not per project)

| Class | Seed ₽/h | Which units |
|---|---:|---|
| org S / M / L | 1000 / 1200 / 1500 | pre-contract, setup / access, deploy, handover — rate grows with the project tier (a complex spec is architecture work) |
| R1 simple | 1000 | templates, Sheets / Excel writers, simple bot FSM, notifications, reports by template, simple imports, audit logs |
| R2 standard | 1500 | documented integrations, LLM extract / classify on clean data, basic RAG, cloud batch STT, parsing, bot dialog, basic checks |
| R3 complex | 2000 | agent orchestration + multi-day state, domain calculation engines, hybrid retrieval tuning, VLM on photos / sketches, nuanced checklist scoring, entity normalization, GPU environment, undocumented integrations, human-review tools |
| R4 hard node | 2500 | realtime voice handling + latency, reading drawings / plans, face detection / identification / cross-camera tracking, local models on GPU, custom CV training |

Fixes (10 % of dev hours) are billed at the project's average dev rate. Hours modifiers for uncertainty (fuzzy rules, noisy input, undocumented API) stay on **hours**; the class stays on **rate**.

**Effect:** the effective rate becomes the complexity coefficient automatically — S ≈ 1100–1250 ₽/h, M ≈ 1500–1600, L ≈ 1600–1960 (hard nodes push it up). No separate global coefficient needed.

## 2. Stages in the КП

1. **Подготовка** — pre-contract agreement of the spec (org rate).
2. **Разработка MVP** — dev units.
3. **Проверка и запуск** — basic checks, deploy, handover; + fixes 10 %.
4. *Optional* **Расширенная проверка и настройка** — eval set by the owner curve (20 h at 6 rules, square root), class R3. Offered for M / L or accuracy ≥ high; for S → skip, offer a short pilot.
5. *Optional* **Пробная эксплуатация** — 4 weeks × 6 / 10 / 15 h per week (S / M / L), class R2; we fix errors from live use.
6. *Optional* **Вторая очередь** — phase 2 list with a rough range.

Separate line: runtime costs of the client (LLM tokens, telephony minutes, ASR / TTS, GPU rent).

## 3. Results (10 projects)

| Project | Tier | h | MVP | + ext. check | MVP / freelance | days / freelance |
|---|---|---:|---:|---:|---:|---:|
| S1 Mailbox → Sheet | S | 35 | 43k | 76k | 1.23 | 0.72 |
| S2 Contracts by templates | S | 40 | 47k | 80k | 1.17 | 0.91 |
| N1 Questionnaire bot + booking (no_ai) | S | 35 | 38k | 66k | 0.12 | 0.36 |
| M1 Cosmetics consultant | M | 58 | 87k | 133k | 0.58 | 0.53 |
| N2 Managers' call control | M | 75 | 112k | 163k | 0.22 | 0.40 |
| N5 Metal structures by sketch | M | 91 | 145k | 185k | 0.29 | 0.97 |
| L1 Supplier agent (MVP) | L | 99 | 156k | 196k | 0.35 | 0.55 |
| N4 Estimate from design docs (MVP) | L | 111 | 197k | 248k | 0.21 | 0.59 |
| N3 Faces from a video archive (access control) | L | 104 | 204k | 244k | 0.34 | 1.15 |
| XL1 Robot call center (MVP) | L | 144 | 274k | 320k | 0.32 | 0.81 |

Observations:
- **Terms fit** (0.4–1.15 of freelance timelines) → our hour volumes are plausible.
- **Prices for M / L are 0.2–0.35 of freelance `budget_max`** even with complexity rates. Either freelance budgets are inflated (owner: not trusted), or our rates are low — owner decision.
- **N1** (no AI, gate `no_ai`): ~38k of real work vs 320k on freelance — a clear example of «numbers from the ceiling».
- **Extended check for S** almost doubles the price → offer it only for M / L or accuracy ≥ high.

## 4. New projects — classification and stack

### N1 — Telegram questionnaire bot + booking (320k / 30 d)

Link → video + description → 4–5 questions → Google Sheets → free dates from Google Calendar → booking → notification in Telegram.
Classification: **gate `no_ai`** — no AI anywhere (FSM bot). We decline; the breakdown is only for scale.
Stack (if done): aiogram FSM, gspread, Google Calendar API (free slots + event), Telegram notifications.

### N2 — Control of managers' calls (500k / 60 d)

The agent sets tasks to managers, asks about the results of conversations / sent offers, listens to calls, checks whether all sales arguments were used.
Classification: voice × documents → **speech_analytics**, secondary: agent-lite actions (tasks, questions to managers). Tags: integrations amoCRM + telephony; diarization yes; output checklist score + CRM tasks + digest; checklist ~10 criteria (default); PD ordinary (call records). Hard nodes: 0.

| Layer | Choice | Why |
|---|---|---|
| Input | call records from amoCRM / telephony API, by schedule | records already linked to deals |
| STT | cloud async STT with diarization (SpeechKit / SaluteSpeech) | PD ordinary → RU cloud; batch is cheap |
| Analysis | LLM: checklist scoring with quotes + call summary + next steps | explainable score for the head of sales |
| Actions | amoCRM notes / fields / tasks; Telegram bot asks managers about results, reminders | «ставить задачи, спрашивать по результатам» |
| Output | daily digest to the head of sales | control |

### N5 — Metal structures: price by photo / sketch (500k / 30 d)

Gates, wickets, fence sections: price by photo / size / sketch, materials, weight, cutting, foundations design, tech cards, visualization; «any variants».
Classification: vision × documents → **image_analysis**, `ai_partial` + **`simpler_possible`**: most of the value is a **parametric calculator** (not AI); AI = photo / sketch → parameters. Foundations design / CAD → out of MVP. Hard nodes: 0 (VLM on sketches is R3, not a hard node).

| Layer | Choice | Why |
|---|---|---|
| Input | Telegram bot / web form: product type, sizes, photo / sketch | sales manager flow |
| AI | VLM (cloud, PD none): sketch / photo → type, sizes, decor elements | the only AI part |
| Logic | parametric models of 3 products (Python): profiles, weight tables, cutting (1D cutting heuristic) | deterministic, verifiable |
| Data | materials price list from Excel | client's prices |
| Output | materials sheet + price (Excel), tech card (docx template), SVG scheme from parameters | visualization without image generation |

### N4 — Estimate from design documentation (950k / 60 d, MVP)

Upload project docs (PDF, DWG export, DOCX, Excel, images) → extract parameters (area, floors, foundation, walls, roof, rooms) → estimate (foundation, walls, slabs, roof, windows / doors) by a price base with regional coefficients → Excel / PDF report; Yandex Disk, Bitrix, minimal UI.
Classification: text + vision × documents → **documents_pipeline**, tier L, extra modality vision (plans). Hard nodes: 1 (reading drawings) + accuracy high (money).
MVP: private houses, PDF / DOCX / images (no DWG), 5 sections by the client's formulas, Excel report, **mandatory parameter review screen**. Phase 2: DWG, PDF report, Bitrix + Yandex Disk, coefficient management UI (+50–70 h).

| Layer | Choice | Why |
|---|---|---|
| UI | minimal web: upload → analyze → **review / edit parameters** → generate | a person confirms numbers before money |
| Parsing | PyMuPDF / pdfplumber, python-docx, openpyxl | text and tables |
| AI | VLM (cloud OK, PD none) for plan pages; LLM extraction with schema + confidence + cross-check between documents | drawings are the risky part |
| Calculation | Python engine by sections with the estimator's formulas; price base Excel / Sheets + regional coefficients | the core value is domain logic, not AI |
| Output | Excel report by the client's template | stated |

### N3 — Faces from a video archive vs access-control log (600k / 30 d)

3 months of camera recordings → per person per day: how many times and in which interval they were seen, with a face photo. Goal: find employees who checked in by biometric access control in the morning, did not work, and came back only in the evening.
Classification: vision × stream (archive) → **video_stream**, identification yes. Hard nodes: 4 (biometrics = sensitive PD, identification = critical accuracy, GPU, video volume) → variants + `manual_review`.
**Legal:** biometric processing of employees needs written consent (152-FZ); results affect people → human review is mandatory.

| Layer | Choice | Why |
|---|---|---|
| Input | NVR / DVR export → ffmpeg decoding, 1–2 fps sampling, production hours only | ~thousands of video hours |
| Detection | face detection + embeddings (InsightFace: SCRFD + ArcFace) on GPU | standard open stack |
| Identity | **variant A:** match against employee photos (access-control / HR gallery) — more accurate, less work; **variant B:** unsupervised clustering (HDBSCAN) | A is preferable if photos exist |
| Dedup | tracking within a camera + merging across cameras | one person = one card |
| Review | simple tool to merge / split clusters | critical accuracy |
| Output | per-person daily timeline + face crops (Excel / PDF); comparison with the access-control log → anomalies | the client's goal |
| Deploy | on-prem / rented RU GPU server for a one-time run | biometrics must not leave the contour |

Variant C (cheapest): only entrance cameras + access-control log.

## 5. Assembly — the whole estimate in one pass

1. **Gate** (content / no_ai / unclear / scam / stack) → fixed reply, stop.
2. **Type** = modality × mode; **tags** stated / default (unknown → assumption).
3. **Units** = type template + tag rules + common org units; `llm_extra` / `free` if no rule matched.
4. **Unit hours** = base × √(n / n_default) × uncertainty adds.
5. **Unit rate** = class R1–R4; org rate by tier.
6. **Hard nodes** → self-review: variants, MVP cut, phase 2 list, `manual_review`.
7. **Stages** with prices: preparation → MVP → check & launch (+ fixes) → optional extended check, pilot, phase 2; runtime costs separately.
8. **Calendar**: (all hours − pre-contract − fixes) × 1.2 / 3 h per day.
9. **КП**: understanding + assumptions, stack table per layer, stages with prices, variants (if hard nodes), questions, risks, disclaimer «окончательную стоимость называет инженер после разбора».

## 6. Owner decisions

1. Rate classes R1–R4 = 1000 / 1500 / 2000 / 2500 and org 1000 / 1200 / 1500 as seeds?
2. Extended check only for M / L or accuracy ≥ high?
3. Are the stacks of N2–N5 adequate (especially N3 variant A vs B, N5 «calculator, not AI»)?
