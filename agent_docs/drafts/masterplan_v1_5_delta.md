# Masterplan v1.5 — proposed changes from stage 2a planning (for Architect / owner)

Source: owner dialog 2026-11-01, `plans/stage_2a.md`, contracts `project_profile.md`, `scoring.md`, `estimate_pipeline.md`. Planner does not edit `masterplan.md`; apply these by hand (wording may be adjusted).

## Header
- Version → v1.5 · Changelog line: «v1.5 — S2 split into S2a (estimator core + eval / calibration) and S2b (API / SSE, answer round, writer, КП); estimator = profile facts → code rules → blocks → work items → code stack + smeta scoring; analogs = self-check; search off in S2a; target gate AI + Python / TypeScript; D-030…D-034; amended D-006, D-010, D-017, D-020, D-021.»

## §1 Goal
- MVP sentence: «Stages S0, S0.3, S1–S3» → «Stages S0, S0.3, S1, S2a, S2b, S3».

## §2 Spec clarifications — rows to change / add
| Question | Answer | Decision |
|---|---|---|
| Price | Smeta: LLM splits the ТЗ into catalog work items (volumes, complexity reasons); code → hours (per-item adds, `k_agent`) → 1500 ₽/h, min 30 000 ₽; weeks = (dev + test) × 1.2 / 20 h, pre-contract and fixes outside the timeline | D-006 (amended), D-031 |
| Analog lookup / base | Category = profile primary task type + tags from profile facts; no vectors; analogs = self-check (`budget_max`, `timeline_max_days`), base-driven switch for an early period | D-017 (amended), D-033 |
| Estimator stability | Profile = facts with evidence from closed lists; deployment / PD / accuracy / latency / stack by rules | D-030 |
| Target projects | AI applications in Python / TypeScript only; no AI or other required language → «не наш профиль», no price | D-032 |
| Clarification | Only price-moving questions, computed after the full estimate (impact ≥ 10 %); cap in config; leftovers → «уточнить до начала разработки» with default + price effect | D-020 / D-021 (amended) |
| Web search | Off in S2a; later dev drift job (search vs stack catalog) as owner signal | D-010 (amended) |
| Estimator validation | 50–60 AI tasks of the base; price / days in 50–110 % of `budget_max` / `timeline_max_days`; calibration by owner | D-034 |

## §3 Stages — replace the S2 row by two rows
| Id | Goal | Modules | Exit criterion | Verify |
|---|---|---|---|---|
| S2a | Estimator core: profile (facts → rules), blocks, work items, stack rules (researched catalog), smeta scoring, analog index + self-check, price-sensitivity questions; CLI; eval on 50–60 base tasks + owner calibration | estimator, pricing, analogs, llm, dev/eval, dev/analogs_build | offline gates; stack catalog reviewed; PD recall ≈ 100 %, no rich-UI / GPU false positives; stability (3 runs, hours max/min ≤ 1.25); band share price ≥ 60 % / days ≥ 50 % after calibration; owner sign-off | offline + live eval + owner report review |
| S2b | Client-facing estimator: `POST /estimate` + SSE, one answer round, writer slot texts, КП HTML (Jinja2) + plain text, widget «Оценить ТЗ», 1 estimate / IP / day | estimator, proposal, api, landing, content | E2E: ТЗ → questions → КП; no analog disclosure; no ₽ from the LLM; limits; КП print OK | offline + live smoke + HITL |

## §4 Modules — rows to change
| Module | What it does | Input | Output | Success check |
|---|---|---|---|---|
| analogs | build: profile step on CSV → index without text; runtime: category + tags → aggregates for self-check | CSV; profile | `n_similar`, medians of max bid / max days, confidence | build report; lookup tests |
| estimator | profile facts → rules → blocks → work items → stack rules → questions; modes | redacted ТЗ + mode flags | `EstimateResult` | eval: profile quality + stability |
| pricing | smeta scoring: catalog items × adds × `k_agent` + overheads → price / weeks; sensitivity | work items, profile, config | `Estimate` | unit tests + band share |
| proposal | S2b: writer slots + КП render | `EstimateResult` + format | HTML / text | no analog text, no LLM ₽ |

## §5 Libraries
- jinja2: stage S2 → **S2b**, status `pending ✅` → `approved, install in S2b`.

## §6 Folders
- Add: `config/estimator/` (profile vocabularies, rules, questions, block kinds, stack catalog) — rule action: `paths-access` row (draft in `agent_docs/drafts/cursor_rules/rules/paths-access.mdc`).

## §7 Decisions log — append
- **D-030 Estimator profile = facts from the LLM, conclusions from code.** The LLM fills closed-list facts with confidence + evidence; deployment, PD level, accuracy / latency tiers, interface downgrade, RAG trap, stack and hours are config rules; defaults for unknowns. Why: the reference produced unstable free-text КП (React for trivial tasks, missing PD warnings). Rejected: one-pass analyst / architect / writer free text.
- **D-031 Smeta scoring.** Catalog of work items (owner seed `docs/scoring_plan.md`); per-item complexity adds by block scope (additive, cap 2.5); `k_agent` 0.6 (agents write code, hours = owner time); test share by accuracy tier; pre-contract (ТЗ + agreement) and fixes billed but outside the timeline; 1500 ₽/h; min 30 000 ₽; 20 h/week × 1.2. Rejected: one project-wide coefficient (a complex agent behind a plain bot must not inflate the bot).
- **D-032 Target gate.** Only AI applications in Python / TypeScript. No AI → «не наш профиль» + lead form, no price; explicitly required other development language → out of scope; API integration with a client system in another language stays in scope.
- **D-033 Analogs = self-check.** Our estimate from effort; analog medians (`budget_max`, `timeline_max_days` — bid min is junk) raise an internal `above_market` flag; `pricing.primary: effort | analogs` switch for an early period.
- **D-034 Estimator validation and calibration.** 50–60 AI tasks of the base, pre-labelled by the strongest model and corrected by the owner (confidential, ignored folder); target 50–110 % of max price / max days; calibration = owner decision (rate, `k_agent`, family norms), no auto-fit.
- Amend **D-006**: LLM → work items (keys, volume ranges, reasons), never hours or ₽.
- Amend **D-010**: search off in S2a; future drift signal only.
- Amend **D-017**: category = profile primary task type; tags = profile facts; index built by the same profile step.
- Amend **D-020 / D-021**: clarification = price-sensitivity questions after the full estimate; `max_per_round` in config; round cap 1 kept; leftovers in the КП with the default used.

## §8 Risks — replace the S2 line
- S2a: owner labelling effort (50–60 tasks); seed catalog hours; bid data quality (only max values usable, 4 months, 269 priced rows); stack catalog freshness (no search); provider stability for 3× eval runs.
- S2b: SSE + answer-round UX; writer slots from the reference КП; КП print CSS; jinja2 install; estimate limit + abuse.
