# Contract: project profile (estimator classify → derived)

Status: REFINED in stage 2a_v2 estimator rewrite Phase A amended (Planner 2026-11-15) · was REFINED in stage 2a_v2 estimator rewrite Phase A · was REFINED in stage 2a_v2 · was REFINED in stage 2a.

Changelog:
- S2a: Facts from the LLM, conclusions from code; gate (AI + Python / TypeScript); task-type taxonomy; derived PD / deployment / accuracy / latency / load; defaults; questions via sensitivity.
- **S2a_v2:** Align with APPROVED estimation rules + classification v5: **gates** before estimate; **domain = modality × mode** → 7 types + `free`; tags drive composer units; hard nodes + complexity tier; `simpler_possible`; clarification answers always redacted (EST-001). Legacy 17-type list may map → v5 types during migration.
- **S2a_v2 estimator rewrite (Phase A DRAFT):** implementation split — LLM client returns `ProfileFacts` (Pydantic); `GatePolicy` + `TypeMatrix` + `ProfileDeriver` (code, config-injected) produce `Profile.derived`; evidence length and vocab drop counters via `EvidenceNormalizer` / `FactCoercer` with named limits (contract «≤ 200 chars» = config field, one place). Field-level schema unchanged.
- **Phase A amended:** same field intent; package home is `estimator.domain` (derive/gate) + `adapters.llm_profile` (strict DTO, EST2-005); request answers via `contracts.requests` with question_key safety (EST2-001). Prompt/schema/vocab must be **adapted** to match — not assumed identical to current `estimate_profile_v2`.

## Purpose
Turn a redacted ТЗ into a **stable** structured profile. The LLM extracts facts / signals from closed lists with evidence; code derives gate, type, tags defaults, hard nodes, and modifiers that change stack, units, hours, or KP mode. Feeds composer (`estimate_pipeline.md`), scoring (`scoring.md`), and KpDocument (`kp_document.md`).

## Input
- Redacted ТЗ text (guard; ≤ `estimate.max_tz_chars`).
- Optional clarification answers `[{question_key, answer_text}]` — each answer **redacted and bounded** before concat / LLM (EST-001).
- Config: `config/estimator/profile.yaml`, `types.yaml` (vocabularies, defaults, derivation, hard-node rules).

## LLM output — `ProfileFacts` (task `estimate_profile` / `estimate_classify`, JSON)

Every fact: `{value, confidence: stated | inferred | unknown, evidence: "≤ 200 chars" | null}`. Unknown vocabulary values dropped (counter).

### Gate signals (before price)
`content_generation` | `no_ai` | `unclear` | `scam_illegal` | `stack_not_supported` — see estimation rules. Code maps to `gate: estimate | decline` + fixed `decline_reason`.

### Domain
| Fact | Values |
|---|---|
| `modality` | `text` / `voice` / `vision` |
| `extra_modalities[]` | subset of modalities |
| `mode` | `dialog` / `documents` / `agent` / `stream` |
| `project_type` | `chat_bot` / `documents_pipeline` / `agent` / `voice_bot` / `speech_analytics` / `image_analysis` / `video_stream` / `free` |

Code may derive `project_type` from modality × mode when the model is inconsistent (tie-breaks in classification v5).

### Tags (type-specific + common)
Common: `channels[]`, `integrations[]`, `integration_kind`, `ui`, `volume`, `accuracy`, `pd_level` signals, `deployment` signals, `languages`, …  
Per-type tags: as in `drafts/stage_2a_classification_v5.md` (knowledge, scenario, actions, source, operation, tools, telephony, …). Full enums live in `types.yaml` — contract lists categories, not every enum string.

### Other facts (keep / evolve from S2a)
`simpler_possible`, `pd_signals[]`, `load_signals[]`, numeric load hints, `deploy_explicit`, `interface` / `rich_ui_signals[]`, `accuracy_signals[]`, `latency_signals[]`, `client_tech[]`, `client_language`, `content_languages`, IO hints for KP (`inputs_stated[]`, `outputs_stated[]` or extracted in a sibling slot task), risk **signals** (not final risk rows).

Legacy S2a `task_types.primary` / secondary: if still present in prompts during migration, map into `project_type` + tags; do not keep two conflicting SSOT long-term.

## Derived fields (code)

| Field | Rule sketch (thresholds in config) |
|---|---|
| `gate` | decline on gate signals / unsupported required language; else estimate |
| `project_type` | modality × mode (+ free) |
| `pd_level` | sensitive / ordinary / none from signals |
| `load_level` | tiny / medium / high |
| `deployment` | cloud / ru_cloud / on_prem_*; GPU never for tiny load |
| `accuracy_tier` | standard / high / critical |
| `latency_tier` | from mode + signals |
| `hard_nodes[]` / `hard_node_count` | sensitive PD, on-prem GPU, realtime voice/vision, custom training, browser w/o API, outbound at scale, undocumented integration, critical accuracy, volume H, free/custom |
| `complexity_tier` | S / M / L from tag points + hard nodes |
| `kp_mode` | `standard` \| `complex_conditions` (rules: sensitive domain, ≥3 hard nodes, L+hard, rule_draft, free, custom_unit) |
| `assumptions[]` | unknowns → defaults (feeds questions / KP proposals) |
| `client_tech_verdicts[]` | accept / alternative / constraint |
| `flags[]` | `simpler_possible`, `rag_trap`, `rule_draft`, … |

## Output
`Profile{facts, derived, assumptions[], flags[], prompt_version, model}`. Client KP shows short understanding from derived + slot texts — never analog evidence.

## Errors
Schema violation after one repair → `provider_unavailable`. Empty type with AI scope → `free` or `other_ai`-equivalent flag + defaults. Bad config → `AppConfigError`.

## Success check
Offline: each gate; modality×mode → type; defaults; GPU never for tiny; hard-node counting; EST-001 answers with pd_vectors never reach canned LLM raw. Live: PD recall; no rich-UI/GPU false positives on simple fixtures; stable derived type/tags across repeats for fixtures.

## Open points
Exact tag point table for S/M/L (seed from classification v5 §6); optional votes=3; freeze legacy 17-type removal date after composer default.
