# Estimation rules — consolidated (S2a → S2b)

Status: **APPROVED** by owner 2026-11-13 (dialog). Details in `stage_2a_classification_v5.md`, `stage_2a_work_units_v1.md`, `stage_2a_stack_walkthrough_v1.md`, `stage_2a_cost_breakdown_v1.md`, `stage_2a_cost_breakdown_v2.md`. Module-hour anchors: `proj_data/components_catalog.json` (gitignored). The bot gives a **preliminary** estimate; the final price is always set by the owner.

## Stage 1 — Classification (domain, complexity)

1. **Gate** (no estimate, fixed reply + lead form): `content_generation` (articles/posts/auto-posting; image/video gen; video avatars/lipsync; voice cloning / one-shot TTS), `no_ai` (AI «для галочки», FSM without LLM, Make/n8n/WordPress wiring without AI logic, local-model install+API bridge only, real tabular ML), `unclear` («опишите задачу чётче»), `scam_illegal` (mass registrations, spam, fake reviews, account theft, bypassing blocks), `stack_not_supported`. Details: `stage_2a_classification_v5.md` §1.
2. **Domain = modality × mode**:
   - modality: text / voice / vision (+ `extra_modalities[]`);
   - mode: dialog / documents (not realtime) / agent (intermediate stages, own actions) / stream (realtime cameras);
   - → 7 types: `chat_bot`, `documents_pipeline`, `agent`, `voice_bot`, `speech_analytics`, `image_analysis`, `video_stream` (+ `free` if nothing fits).
3. **Project modifiers**: PD level, latency (derived from mode), deployment, accuracy, volume tier.
4. **Complexity**: tier S / M / L by tag points; count of **hard nodes** (sensitive PD, on-prem GPU, realtime voice / vision, custom training, browser without API, outbound at scale, undocumented integration, critical accuracy, volume H, free category).
5. Flag `simpler_possible` when most of the value is non-AI (templates, calculators, FSM bots).

## Stage 2 — Decomposition into blocks (units)

0. **Stack and effort come only from written rules** (type templates, tag rules, units catalog, stack catalog). The LLM extracts facts and picks rules; it never invents hours.
1. Units = **type template** + **tag rules** + **common org units** (preparation, setup, deploy, handover).
2. No rule matched, in this order:
   1. a close rule exists but a tag value is uncovered → LLM adds ≤ 2 catalog units (`llm_extra`);
   2. **no similar rule at all → research agent**: searches the web (abstract domain query only — no client text or PD in the query), drafts a **new rule** (type, units, stack options, risks, sources); the estimate uses it with an **unfamiliar-domain coefficient** (seed +30 % on the hours of the units it introduced) and flag `rule_draft`; the draft goes to owner review before it joins the rule base;
   3. research gives nothing usable → `custom_unit` S / M / L ≈ 11 / 16 / 28 h + manual review.
   Any of these → the КП is marked as a **conditional estimate** (Stage 4, «сложные условия»).
3. **Stack per unit is chosen after the modifiers** (PD, realtime, deployment, volume) — the same type can give different stacks.
4. **Complex or unfamiliar domain → the simplest variant first** as a hypothesis check (e.g. calculator before a «smart agent»); the next stage is re-estimated after the hypothesis is confirmed.
5. Tier L or ≥ 2 hard nodes → **MVP + 2–3 variants + phase 2 list** with a rough range.
6. Sensitive-PD traps → design around them where possible (e.g. faces: anonymous cluster IDs, the operator matches them to people; no identification by the system; legal check stays with the client).

## Stage 3 — Per block: scale, complexity, unknowns

1. **Hours** = base × √(n / n_default) × uncertainty adds (fuzzy rules, noisy input, undocumented API). One square-root rule for all scalable units.
2. **Rate by complexity class** of the unit: R1 1000 / R2 1500 / R3 2000 / R4 2500 ₽/h; org part by tier 1000 / 1200 / 1500. Effective rate = complexity coefficient (S ≈ 1.1–1.25k, M ≈ 1.5k, L ≈ 1.6–2k).
3. **Risk reserve** for complex tasks (something always goes wrong): seed +10 % per hard node on R3 / R4 unit hours, cap 30 %, shown as a separate line.
4. **Unknowns** — two scenarios:
   - **site widget** (interactive): up to **5–6 questions** per estimate; priority: questions that **change the stack** (PD level, realtime, identification, which system / API, simple vs smart variant) > questions that move the price; re-estimate after answers;
   - **exchange task / batch** (no dialog): take the **minimal MVP assumption**, record it, write in the КП «предполагаем так, расчёт сделан для этого варианта; для корректной оценки нужно согласовать».

## Stage 4 — Final estimate and КП

1. **Stages**: preparation → MVP development → check & launch (basic checks, deploy, handover) + fixes 10 % → optional: **extended check** (eval by the owner curve, R3; only M / L or accuracy ≥ high), **pilot operation** (4 weeks, 6 / 10 / 15 h per week), **phase 2**.
2. **Calendar**: (all hours − preparation − fixes) × 1.2 / 3 h per day.
3. **Runtime costs** of the client (LLM tokens, telephony, ASR / TTS, GPU rent) — separate line, not our price.
4. **Self-review by hard nodes**: 0 → normal; 1 → risk note; 2 → variants, low confidence; 3+ → variants, range only, recommend a call.
5. **Deliberate deviations from the ТЗ** — always explained in a soft tone, never as «you are wrong»:
   - **technology named imprecisely**: e.g. «RAG» where a few documents fit in context → a simple document-selection tool without a vector DB, rerankers or chunking (existing `rag_trap` / client-tech verdict `alternative`);
   - **hypothesis first**: high complexity / unfamiliar domain → a separate first stage to check the hypothesis, with its own estimate; the next stage is re-estimated after it;
   - **simpler is enough** (`simpler_possible`), **MVP cut**, **design around sensitive PD** (e.g. anonymous cluster IDs).
   Wording is agreed with the owner at the template stage.
6. **Two КП modes** (wording agreed at the template stage):
   - **standard** — footer only: «КП не является офертой и служит для предварительной оценки»;
   - **сложные условия** — triggered by a sensitive domain (medicine, biometrics, minors, finance), ≥ 3 hard nodes or tier L with hard nodes, an estimate built on draft / researched rules, `free` / `custom_unit`. Banner at the top: the agent cannot estimate this task reliably; the stack is approximate; a review by an engineer is mandatory before any numbers are final.
7. **КП blocks**:
   1. **Входные данные и результат** — how we understood the task, inputs, expected output, assumptions.
   2. **Примерный стек** — per layer, with variants where there are hard nodes.
   3. **Трудозатраты по этапам** — hours, rate class, sum, calendar per stage; risk reserve; optional stages; runtime costs.
   4. **Риски** — hard nodes, legal points (PD, biometrics, call consent, cross-border services).
   5. **Вопросы и необходимые исходные данные** — open questions with the value assumed now; what the client must provide (access, samples, templates, formulas).
   + **Отличия от ТЗ и почему** (if any deviations, item 5 above).
   + disclaimer by КП mode (item 6 above).

## Calibration notes

- Freelance reference is weak: attachments with full specs were not parsed; `budget_max` is the top of a spread, the minimum is junk (bots bid 1 ₽); large budgets are unreliable. Goal is **not** a 100 % fit.
- Use: terms ratio + price ratio for S / M as a sanity check; owner review of reports decides the coefficients.
- **Real Cursor module hours** (`proj_data/components_catalog.json`, 2026-11-13) — check the **units base**, not the process rules:
  - Anchor = coding modules only; ignore discussion / planning / agent-rules overhead (45–65 % of dirty time).
  - Research / stack bake-off (ASR ~21 h, alt architecture ~40 h) → separate line or hard-node / hypothesis stage, not folded into `stt_*` / `vlm_*`.
  - Observed coding anchors (order of magnitude): ASR+diar+VAD ~8 h; speech pipeline ~8 h; LLM summary/report ~2 h; vision analytics ~7 h; vision match+OCR ~3–4 h; custom encoder/ONNX ~14 h; agent orchestrator+prompts ~4–5 h; eval pack ~4 h; catalog/DB/search ~1–3 h; thin API ~1–2 h; Docker deploy ~0.5–1.5 h (GPU/VPS up to ~1.5).
  - **UI / web**: measured 1–5 h, but `football_prog` frontend ~3.6 h is likely **under-recorded** (96 prompts / ~40 calendar days — sparse vs other projects); do **not** lower `admin_ui` / web seeds to that floor. Prefer ~6–10 h for a simple multi-screen UI with roles (aligned with walkthroughs + `web_app_roles` after `k_agent`), scale up with `n_screens`.
  - Old `catalog.yaml` × `k_agent` 0.4 already lands near these coding anchors for STT; new `units.yaml` should seed from **effective** hours (no second global `k_agent` cut), rate classes R1–R4 as approved.
  - Sim / Webots (~13 h) stays out of the type catalog.

## Open tickets

### T-1 Reference projects (owner 2026-11-12)

During an estimate, pull **relevant projects from the base whose estimates we already reviewed and accepted as adequate** («эталонные оценки»). How exactly to use them is not defined yet — find out during the eval (candidates: sanity check of hours per type × tier, a hint for the composer, an example block for the research agent, analog self-check v2).

Constraints (`pd-boundary.mdc` item 6, D-017):
- a reference = **our structured estimate** (type, tier, tags, units with hours, stack, owner verdict + date), stored in an ignored folder; **no free-text description** from `docs/output.csv`, no title / url;
- lookup by type + tags (+ tier), no embeddings;
- nothing from a reference goes into the client КП except our own aggregates; using references inside runtime prompts needs an owner / masterplan decision.

First step: an «accept as reference» mark in the eval review (owner), plus a reference store and a lookup by type + tags; usage — after the eval shows where it helps.

## Open discussion (not blocking rules ✅)

- **Estimator agent stack** — whether the current runtime / orchestration rule for *this* product’s estimate agent still fits; revisit before / with Planner wiring. Separate from client-project stack catalog.

## Implementation (next — Planner after this ✅)

1. Planner: update `project_profile.md`, `scoring.md`, `estimate_pipeline.md` + S2a/S2b plan (profile v2 with types / tags, units catalog, composer, rate classes, stages, КП template v2). Seed unit hours from calibration anchors above + walkthroughs.
2. Coder: `config/estimator/types.yaml`, `config/pricing/units.yaml`, composer instead of the LLM items step, scoring by stages, questions cap 5–6 for the widget, КП template with the 5 blocks + deviations + two modes.
3. Research agent: web search (Serper / provider-native, D-010) on an abstract domain query → rule draft in a review queue (folder and format — Planner, owner ✅); search was off in S2a, so this needs a plan decision.
4. Tester: offline tests per type; re-profile the eval sample; report per type × tier (price / terms ratios, owner review).
