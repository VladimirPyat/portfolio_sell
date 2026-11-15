# Contract: scoring (units → hours → price / timeline → KP totals)

Status: REFINED in stage 2a_v2 (Planner 2026-11-15) · was REFINED in stage 2a (2026-11-01).

Changelog:
- S2a: smeta on catalog work items; per-item adds; single rate × k_agent; analog self-check; sensitivity questions.
- **S2a_v2:** **units catalog** + composer replace items mainline; hours never from LLM; **R1–R4 + org** rates; √ volume scale; risk reserve on hard nodes; client KP gets **stages + total term/price only** (no hour breakdown); EST-002: normalization / caps / code-added units from tracked config; PRICE-001 spirit: **globally unique unit keys**.

## Purpose
Deterministic estimate (D-006): same unit plan → same hours, price, weeks, and KP `term_ru` / `price_ru`. Lives in `src/pricing/`; called by the estimator pipeline; reused by proposal fill and S4 brief mode.

## Input
- `Profile` (`project_profile.md`): type, tags, derived tiers, hard nodes, assumptions.
- `UnitPlan` (composer): `[{key, volume: {param: [min,max]} | null, volume_source, source, rate_class_override?}]`.
- Config: `config/pricing/units.yaml`, `config/pricing/rates.yaml`, estimator normalize / questions / risks policy YAMLs.

## Units catalog (`units.yaml`)

Identity: **`key` globally unique** (load-time validation; no silent shadowing — PRICE-001). Optional `layer`, `title_ru`, `kind: fixed | scalable`, `scale_param`, `default_n`, `anchors: [{n, hours}]` or base hours, `rate_class: R1|R2|R3|R4|org_s|org_m|org_l`, `when` tag rules (documentation; composer owns matching), `stack_options` refs.

Scalable hours: interpolate anchors in log-log (power / √ family); seed ≈ √ rule (`h ∝ n^0.5`) per estimation rules. TZ range → hours range. Missing volume → type default.

**Custom:** `custom_unit` size S/M/L ≈ 11 / 16 / 28 h + manual review; triggers complex KP mode.

**Unfamiliar research (Phase 2):** +30 % on hours of units the draft introduced; flag `rule_draft`.

Code-added units (deploy, PD, handover, …): keys listed in **tracked policy config** (EST-002), not hard-coded sets in Python.

## Rate classes (`rates.yaml`)

| Class | Seed ₽/h | Typical units |
|---|---:|---|
| org S / M / L | 1000 / 1200 / 1500 | prep, access, deploy, handover (org rate tracks project tier) |
| R1 | 1000 | simple templates, FSM, Sheets writers, notifications |
| R2 | 1500 | documented integrations, clean LLM extract, basic RAG, batch STT |
| R3 | 2000 | orchestration, VLM sketches, undocumented APIs, GPU env, human-review tools |
| R4 | 2500 | realtime voice, drawings, faces / biometrics CV, local GPU models, custom train |

Uncertainty (fuzzy / noisy / undocumented) adjusts **hours**, not class. Risk reserve: seed +10 % per hard node on R3/R4 unit hours, cap 30 %, separate internal line (not a client hour table).

No second global `k_agent` cut on new unit seeds (calibration anchors = effective coding hours). Legacy `catalog.yaml` + k_agent path remains only for deprecated flag.

## Formula (numbers in `rates.yaml`)

```
unit_h     = hours(unit, volume) × uncertainty_mult   # ranges → [min,max]
dev_h      = Σ unit_h for development units
org_h      = prep + deploy + handover (+ …)
reserve_h  = risk_reserve(R3/R4, hard_nodes)
fixes_h    = dev_h × fix_share                        # 0.10
test_h     = optional extended check (M/L or accuracy≥high)
pilot_h    = optional pilot weeks × h/week by tier
total_h    = org + dev + reserve + fixes (+ optional)
price      = max(min_project_price, Σ unit_h × rate_class)
calendar   = (total_h − prep − fixes) × buffer / hours_per_day   # buffer 1.2; 3 h = 1 day seed
term_ru    = format weeks/days band for KP
price_ru   = format ₽ band for KP
```

Stages for KP labels only: **mvp → demo → handover** (+ optional_after_mvp lines). Client KP **must not** list per-unit hours or R-class tables.

Rounding: hours 0.1; price 1 000 ₽; weeks whole (min 1) — configurable.

## Output — `Estimate`
`{units: [{key, volume, hours, rate_class, amount}], stages_internal, dev_h, org_h, reserve_h, fixes_h, total_h, price, weeks, days, term_ru, price_ru, min_price_applied, assumptions[], basis[], review_flags[], analog_check?}`.  
Mapper → `KpDocument.stages` / `term_ru` / `price_ru` / `runtime_excluded` / `optional_after_mvp` (`kp_document.md`).

## Questions (`questions.yaml`)
Interactive cap **5–6** (site); prioritize questions that change **stack / architecture** over pure price. Impact still computable by re-score. `defer_in_kp` / Phase 1 → `arch_questions` + proposals with defaults. Materials checklist = type template, not priced.

## Analog self-check
Unchanged spirit: aggregates only; internal flags; `primary: effort | analogs`. Lookup category = `project_type` (+ tags). No CSV text in runtime prompts.

## Risks (selection; text in KP)
Closed catalog in `config/estimator/risks.yaml`. Emit row only if profile/TZ signal probability ≥ threshold; snippets ≤ 2–3 sentences; no invented risks. Empty → omit §4.

## Calibration
Owner-driven from eval / walkthrough / module anchors (`drafts/stage_2a_estimation_rules.md` Calibration). Changes = YAML changelog lines — no auto-fit.

## Errors
Missing / duplicate unit keys / bad rates → `AppConfigError`. Empty plan after composer+stub → `custom_unit` or `empty_estimate` + min price + low confidence.

## Success check
Unit tests: unique keys; √/anchor curves; each rate class; reserve cap; calendar excludes prep/fixes per rules; KP formatters; determinism; policy injection (EST-002). Fixtures a/b/c produce finite price/term. Legacy worked examples A/B optional behind old flag only.

## Open points
Exact seed hours per unit (Coder seeds from rules + walkthroughs + proj_data anchors); whether analog self-check stays on by default in composer path (default: keep, internal only).
