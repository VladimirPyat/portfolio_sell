# Stage 2a — scoring system (DRAFT for owner discussion)

Status: SUPERSEDED by `contracts/scoring.md` (2026-11-01) — kept as discussion history. Was DRAFT v0.3 (header line kept from v0.2). Source: owner `docs/scoring_plan.md` (catalog seed; hours «с потолка», usually inflated) + dialog. Companion: `stage_2a_profile_fields.md`. Becomes `contracts/scoring.md` after owner ✅.

Changelog: v0.2 — owner ✅ on v0.1 questions 1–5; rate 1200–1500 ₽/h; buffer 1.2; spec + agreement happen **before** the contract and fixes **after** the main term → both billed, neither in the timeline; fix share 0.10; seed hours for added items; overhead per functional block only. v0.3 — single rate 1500 ₽/h (band only from volume ranges); days for validation = timeline hours / 3; calibration by owner review of a 50–60 task sample (no auto-fit).

## 1. Principle — estimate like a construction smeta

Coefficients apply to **work items inside blocks**, never to the whole project. Complex agent pipeline behind a plain Telegram bot → only the logic item gets a high coefficient. Realtime voice bot with trivial logic → voice channel, STT, TTS get the realtime add, logic stays ×1.0.

Code is written by agents; hours = **owner time**: setting tasks, reviewing, integrating, fixing the odd failure.

## 2. Pipeline

```
ТЗ → profile (facts, closed lists)
   → blocks (catalog block kinds)
   → work items: catalog key + volume (range) + complexity reasons (closed list)
   → code: item hours → dev hours × k_agent
   → code: test, pre-contract, fixes
   → code: price band (all hours), weeks band (dev + test only)
   → code: self-check vs analog band (flag, not override)
```

The LLM outputs only catalog keys, volumes (with evidence or `assumed`), reason keys. No hours, multipliers, or ₽. Unknown keys dropped; unmatched block → `other_ai` manual-review flag. Code adds `deployment.docker_vps` by default (unless `inside_client_system`) and `pd_measures` / `quality` items from the profile.

## 3. LLM output shape

```
blocks: [
  { kind: "agent_logic",
    items: [ { key: "multi_agent", volume: {n_agents: [3, 4]}, volume_source: "assumed",
               reasons: ["many_edge_cases"], evidence: "…" } ] },
  { kind: "input_channel", items: [ { key: "telegram_bot", reasons: [] } ] }
]
```

Volume range → hours band. `assumed` on a high-impact item → КП assumption line and/or clarification question.

## 4. Catalog — base hours (owner seed; ★ = Planner seed, calibration corrects)

«Eff.» = base × `k_agent` 0.6, before complexity adds.

### input_channel
| Key | Base h | Eff. h |
|---|---|---|
| http_webhook | 8 | 4.8 |
| telegram_bot | 12 | 7.2 |
| max_bot ★ | 12 | 7.2 |
| vk_bot ★ | 12 | 7.2 |
| whatsapp ★ | 16 | 9.6 |
| email_imap | 15 | 9 |
| site_widget | 20 | 12 |
| voice_sip | 25 | 15 |
| site_parsing | 20 + 5·N_sites | 12 + 3·N |

### understanding
| Key | Base h | Eff. h |
|---|---|---|
| classify_binary | 15 | 9 |
| classify_multi | 15 + 4·(N_classes − 1) | 9 + 2.4·(N − 1) |
| extract_fields (≤ 7) | 20 + 3·N | 12 + 1.8·N |
| extract_fields (> 7) | 41 + 5·(N − 7) | 24.6 + 3·(N − 7) |
| llm_generation ★ (summary, drafts, descriptions) | 12 | 7.2 |
| ocr_printed | 20 | 12 |
| ocr_handwritten | 35 | 21 |
| ocr_tables_forms | 40 | 24 |
| stt_basic | 25 | 15 |
| stt_diarization | 35 | 21 |
| vision | 40 | 24 |
| cv_finetune | manual | — |

Classification items carry a variant `classic_nlp` | `llm` («либо / либо» in the КП; same hours in S2a).

### agent_logic
| Key | Base h | Eff. h |
|---|---|---|
| linear | 20 | 12 |
| branching | 30 | 18 |
| dialog_memory | 45 | 27 |
| multi_agent | 60 + 15·max(0, N_agents − 2) | 36 + 9·max(0, N − 2) |
| tool_calling ★ | 5·N_tools | 3·N |

### knowledge (RAG)
| Key | Base h | Eff. h |
|---|---|---|
| tiny (≤ 50 pages, in prompt) | 15 | 9 |
| small (50–200 pages) | 30 | 18 |
| medium (200–1000, pgvector) | 45 | 27 |
| large (1000–10 000, Qdrant) | 70 | 42 |
| very_large (10 000+) | 100 + 0.005·N_docs | 60 + 0.003·N |
| corpus_ingestion ★ | 4 per format (+ 8 if scans) | 2.4 per format (+ 4.8) |
| corpus_sync ★ | periodic 8 / live 16 | 4.8 / 9.6 |

### matching
| Key | Base h | Eff. h |
|---|---|---|
| rules ≤ 5 | 15 | 9 |
| rules 5–15 | 25 | 15 |
| rules 15–30 | 35 | 21 |
| rules 30+ | 45 + 3·min(10, N_cat) + 2·max(0, N_cat − 10) + 2·N_filters | × 0.6 |

### integrations (each)
| Key | Base h | Eff. h |
|---|---|---|
| google_sheets / excel | 10 | 6 |
| bitrix24 / amocrm | 15 | 9 |
| google_calendar | 8 | 4.8 |
| 1c | 25 | 15 |
| telephony | 20 | 12 |
| custom_api | 20 | 12 |
| marketplaces (WB / Ozon) | 25 | 15 |
| telegram_send | 8 | 4.8 |
| email_send | 10 | 6 |

### output_channel
| Key | Base h | Eff. h |
|---|---|---|
| text_reply | 8 | 4.8 |
| document_pdf_excel | 15 | 9 |
| crm_write | 10 | 6 |
| email_send | 10 | 6 |
| tts_voice ★ | 15 | 9 |

### ui
| Key | Base h | Eff. h |
|---|---|---|
| none (API / bot) | 0 | 0 |
| simple_admin | 15 | 9 |
| web_app_roles | 30 | 18 |
| dashboard | 40 | 24 |
| rich_spa ★ (only with signals) | 60 | 36 |

### quality ★ (added by code from accuracy tier)
| Key | Base h | Eff. h | When |
|---|---|---|---|
| eval_dataset | 12 + 6 per extra 100 examples | 7.2 + 3.6 | accuracy high / critical |
| multi_model_crosscheck | 16 | 9.6 | critical |
| human_in_loop_flow | 12 | 7.2 | critical |

### pd_measures ★ (added by code from PD level)
| Key | Base h | Eff. h | When |
|---|---|---|---|
| pd_ordinary (masking, consent / policy texts, RU hosting setup, log hygiene) | 16 | 9.6 | `ordinary` |
| pd_sensitive (above + encryption, access audit, on-prem specifics) | 40 | 24 | `sensitive` |
| biometrics | manual | — | biometrics |

### deployment ★
| Key | Base h | Eff. h | When |
|---|---|---|---|
| docker_vps | 8 | 4.8 | default |
| client_server | 16 | 9.6 | on_prem_cpu / client infra |
| gpu_server | 24 | 14.4 | on_prem_gpu only |
| monitoring_basic | 6 | 3.6 | load high / accuracy critical |

## 5. Complexity adds — per item

`k_item = min(2.5, 1 + Σ add)`; additive, capped.

| Source | Key | Add | Applies to |
|---|---|---|---|
| LLM reason | fuzzy_rules | +0.3 | any item |
| | noisy_input (bad scans, noisy audio) | +0.3 | understanding, input_channel |
| | many_edge_cases | +0.3 | understanding, agent_logic, matching |
| | undocumented_api | +0.5 | integrations |
| | legacy_system | +0.5 | integrations, deployment |
| | multilingual | +0.2 | understanding, knowledge |
| Profile (code) | latency realtime | +0.5 | voice / stream input, STT, vision, TTS |
| | latency interactive | +0.2 | agent_logic, knowledge |
| | accuracy high | +0.3 | understanding, agent_logic, matching, knowledge |
| | accuracy critical | +0.6 | same |
| | load high | +0.3 | input_channel, deployment |

## 6. Overheads, price, timeline

| Part | Formula | Billed | In timeline |
|---|---|---|---|
| dev | Σ item_h × k_agent | yes | yes |
| test | dev × 0.10 / 0.20 / 0.35 (max accuracy: standard / high / critical) | yes | yes |
| pre_contract (ТЗ prep + agreement) | 8 + 2 × n_functional_blocks | yes | **no** — before the contract |
| fixes | dev × 0.10 | yes | **no** — after the main term |

`n_functional_blocks` = blocks except `quality`, `pd_measures`, `deployment`.

```
total_h = dev + test + pre_contract + fixes
price   = [total_h_min, total_h_max] × 1500, floor 25–30k ₽   # band only from volume ranges
timeline_h = (dev + test) × 1.2                                 # buffer 1.2
weeks   = round(timeline_h / 20)                                # 20 h/week, shown in КП
days    = timeline_h / 3                                        # 3 working hours = 1 day, validation only
```

КП wording: «срок разработки N недель после согласования ТЗ; исправления по итогам приёмки — после сдачи».

## 7. Worked examples (k_agent 0.6, before calibration)

### A. Multi-agent (3) + Telegram + amoCRM, accuracy high

| Block | Item | Base | Adds | k | Hours |
|---|---|---|---|---|---|
| input_channel | telegram_bot | 12 | — | 1.0 | 12 |
| agent_logic | multi_agent(3) | 75 | many_edge_cases, accuracy_high | 1.6 | 120 |
| integrations | amocrm | 15 | — | 1.0 | 15 |
| quality | eval_dataset (≤ 100) | 12 | — | 1.0 | 12 |
| deployment | docker_vps | 8 | — | 1.0 | 8 |
| | | | | Σ | 167 |

dev 167 × 0.6 ≈ 100 · test 20 · pre_contract 14 (3 functional blocks) · fixes 10 → **≈ 144 h**, **≈ 216k ₽**, timeline (100 + 20) × 1.2 = 144 h → **≈ 7 weeks** (48 days for validation).

### B. Realtime voice bot, simple linear logic, tiny FAQ, accuracy standard

| Block | Item | Base | Adds | k | Hours |
|---|---|---|---|---|---|
| input_channel | voice_sip | 25 | realtime | 1.5 | 37.5 |
| understanding | stt_basic | 25 | realtime | 1.5 | 37.5 |
| agent_logic | linear | 20 | — | 1.0 | 20 |
| knowledge | tiny | 15 | — | 1.0 | 15 |
| output_channel | tts_voice | 15 | realtime | 1.5 | 22.5 |
| deployment | docker_vps | 8 | — | 1.0 | 8 |
| | | | | Σ | 140.5 |

dev ≈ 84 · test 8 · pre_contract 18 (5 functional blocks) · fixes 8 → **≈ 119 h**, **≈ 179k ₽**, timeline (84 + 8) × 1.2 ≈ 110 h → **≈ 6 weeks** (37 days for validation).

## 8. k_agent and calibration

`k_agent` = one global multiplier on catalog dev hours: «catalog hours are inflated; with agents writing code the owner spends about this share». Overheads are not multiplied (pure owner time). Fixed start 0.6.

Calibration is an **owner decision from a report**, not an automatic fit: the estimator runs on a sample of 50–60 base tasks; the report shows per task and per category / block family the ratios our price / `budget_max` and our days / `timeline_max_days`. Almost everything above the band → lower the rate or `k_agent`; skew in one category / block family → fix that family's catalog norms. Changes go to config with a changelog line.

## 9. Self-check vs analogs and validation

- Analog band (category + tags, aggregates only, D-007): our price / days far above what many bidders offered (thresholds in config) → internal `review_flag`, not in the КП. Config `pricing.primary: effort | analogs`, default `effort`.
- Validation (`dev/eval`, local only, CSV never in git / prompts of the runtime): `defer_in_kp` mode; R = `budget_max`, `timeline_max_days` ✅; compare before the min price floor; skip `no_ai` / `out_of_scope`; target price and days ∈ [0.5 R, 1.1 R].
- Sample: 50–60 AI tasks from the base (pre-labelled profile, owner-corrected).
- S2a exit ✅: price in band ≥ 60 %, days ≥ 50 % (after owner calibration, reported on tasks not used to tune); stability — 3 runs per task, hours max / min ≤ 1.25.
- Days: ours = `(dev + test) × 1.2 / 3` (3 working hours = 1 day) vs R.
