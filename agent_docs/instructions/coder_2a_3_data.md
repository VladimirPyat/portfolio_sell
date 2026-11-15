# Coder instructions — Stage 2a, part 3: analog index build + eval sample, pre-labelling, runs, report

**Role:** @Coder · **Run order:** `coder_2a_1_research.md` → `coder_2a_2_core.md` → **this file** → owner labelling review → @Tester `tester_2a.md`
**Plan:** `agent_docs/plans/stage_2a.md` (§7 exit, §8 eval procedure)
**Contracts (binding):** `project_profile.md`, `scoring.md` §Analog self-check / §Calibration, `estimate_pipeline.md`
**Rules:** `pd-boundary.mdc` (item 6 analog base), `paths-access.mdc`, `tooling.mdc`, `command-execution.mdc`, `documentation.mdc`

**Run Mode:** code is written in the sandbox (offline). The **live batch** (index build + pre-labelling) needs the provider key and network → one script, shown to the owner first, run once with `required_permissions: ["all"]` (or by the owner in his terminal). Recommend the owner keeps the default run mode; only this one escalated run is needed in part 3.

**Hard rules**
- `docs/output.csv` is confidential: read only by `dev/` code; every derived file with text (title, description, url, evidence quotes) lives only under ignored folders `data/eval/work/estimator/` and `data/eval/results/estimator/`; the analog index `data/analogs/index.jsonl` has **no** text fields at all. Nothing of it goes to git, `agent_docs/`, prompts of runtime steps, or logs.
- CSV descriptions may contain contacts → `guard.redact_text` before any LLM call.
- Live scripts are resumable (skip ids already done), have a concurrency cap (default 4) and write metadata-only logs.
- No new dependencies; stdlib `csv` / `json` / `statistics`.

---

## Acceptance criteria

1. `dev/analogs_build`: `build` reads the CSV, parses bids, runs the profile step (task `estimate_profile`) on each redacted description, writes `data/analogs/index.jsonl` + `data/analogs/build_report.md` (counts only).
2. `dev/eval` subcommands `sample`, `prelabel`, `review-export`, `review-import`, `run`, `report` work as below; `estimate` from part 2 unchanged.
3. Live batch script `scripts/estimator/live_batch.sh` (`build-index`, `prelabel`, `eval-run` targets) — sources `env.sh`, no deletes.
4. Live batch executed once for `build-index` + `prelabel` + `review-export` (after owner approval of the escalation); the owner gets `labels_review.csv` to check.
5. `scripts/dev/check.sh` green; `manuals/quickstart.md` + `manuals/configuration_guide.md` updated; progress line `READY_FOR_REVIEW (part 3)` (counts, run time, provider errors, where the review file is).

## 1. `dev/analogs_build/` — `PYTHONPATH=src uv run --locked python -m dev.analogs_build build [--limit N] [--concurrency 4]`

- Input `docs/output.csv` (columns: `project_id, url, title, published_at, description_clean, budget_raw, budget_min, budget_max, timeline_raw, timeline_min_days, timeline_max_days, responses_count, skills`).
- Bids: use `budget_max`, `timeline_max_days`, `responses_count` only (bid min is junk); empty → null.
- Profile per row (`estimate_profile`, same validation as the estimator) → `ai_scope`, `category = task_types.primary`, `family`, `tags` = secondary task types + integrations + `interface` + data formats + PD signals + load signals (prefixed, e.g. `int:amocrm`, `ui:messenger_bot`).
- Work cache (resumable): `data/eval/work/estimator/profiles_all.jsonl` (`project_id` + full profile incl. evidence — ignored folder).
- Index row: `{id: <sequential int>, ai_scope, category, family, tags[], budget_max, timeline_max_days, responses}` — `id` is a local sequence, **not** the fl.ru `project_id`; the id → project_id map stays in the work folder.
- Build report (`data/analogs/build_report.md`, ignored folder): rows total / with bids / per `ai_scope` / per category; failures; tokens; duration. No text.

## 2. `dev/eval/` subcommands

All under `PYTHONPATH=src uv run --locked python -m dev.eval <cmd>`; paths default to `data/eval/work/estimator/` and `data/eval/results/estimator/`.

| Cmd | What |
|---|---|
| `sample [--n 55] [--seed 42]` | from `profiles_all.jsonl` + CSV: `ai_scope ∈ {ai_core, ai_partial}`, `budget_max` and `timeline_max_days` present, prefer `responses_count ≥ 3`; stratified by category (proportional, ≥ 2 per category where available); writes `sample.jsonl` (`sample_id` 1..N, `project_id`, redacted description, bids) |
| `prelabel [--concurrency 4]` | task `estimate_prelabel` on each sample description → `labels_prelabel.jsonl` (full profile) |
| `review-export` | `labels_review.csv` for the owner (UTF-8 with BOM for Excel): `sample_id, title, url, budget_max, timeline_max_days`, then for each key field `<field>_pre` + empty `<field>_owner`: `ai_scope, primary, pd_level, deployment, accuracy_tier, latency_tier, interface_final, corpus_size`, plus `comment`. Allowed values listed in a second file `labels_review_values.md` |
| `review-import` | reads the owner-edited CSV; empty `_owner` = accept prelabel; validates values against `profile.yaml`; writes frozen `labels_frozen.jsonl`; prints counts of changes per field |
| `run [--runs 3] [--concurrency 4] [--run-id <ts>]` | `estimate(..., policy=defer_in_kp)` per sample task × runs → `results/estimator/<run_id>/runs.jsonl` (full `EstimateResult` + sample_id + run_no); resumable |
| `report --run-id <id>` | `results/estimator/<run_id>/report.md` + `report.json` |

### Report content (aggregates + `sample_id` only — no title, url, description, evidence)
1. Profile quality vs `labels_frozen`: accuracy per key field; confusion for `primary`; **PD recall** (labelled `pd_level ≠ none` predicted `none` → list of sample_ids); false positives `rich_web_app` / `on_prem_gpu` on tasks labelled otherwise.
2. Stability over runs: share of tasks with identical derived profile; hours max / min per task (share ≤ 1.25); same blocks set share.
3. Band check (before `min_project_price`): `ratio_price = price_mid_raw / budget_max`, `ratio_days = days_mid / timeline_max_days`; share in [0.5, 1.1], below, above; medians; tables per category and per block family (share of hours by family vs ratio).
4. Questions: mean count, top question keys.
5. Cost / latency per step (tokens, ms), provider errors.
6. Config snapshot: rate, `k_agent`, catalog version / changelog head — so runs before / after calibration are comparable.

`price_mid_raw` = price before the min-price floor (expose it in `Estimate` if part 2 did not — coordinate as a deviation).

## 3. `scripts/estimator/live_batch.sh`

```bash
scripts/estimator/live_batch.sh build-index   # dev.analogs_build build
scripts/estimator/live_batch.sh prelabel      # dev.eval sample + prelabel + review-export
scripts/estimator/live_batch.sh eval-run      # dev.eval run --runs 3 + report (Tester / owner after labels are frozen)
```
Sources `scripts/dev/env.sh`, `set -euo pipefail`, `PYTHONPATH=src`, prints where outputs went. No deletes, no email, no uploads. Show it to the owner before the first escalated run (`command-execution.mdc` item 4).

## 4. Live run (once, after the code is green)

1. Show the script; ask the owner to approve `required_permissions: ["all"]`.
2. Run `build-index` then `prelabel` (one escalated command chaining both is fine).
3. Report in the progress line: rows processed, failures, tokens, duration, sample size per category, path of `labels_review.csv`.
4. Tell the owner (Russian, in chat) how to fill `labels_review.csv` and that `review-import` + `eval-run` come next.

## 5. Docs

- `manuals/quickstart.md`: index build, sample / prelabel / review / run / report commands; which need the key + network.
- `manuals/configuration_guide.md`: `config/analogs/analogs.yaml`; calibration workflow (edit `rates.yaml` / `catalog.yaml` with a `changelog:` line → `eval-run` → compare reports).
- `manuals/architecture.md`: data folders `data/analogs/`, `data/eval/work/estimator/`, `data/eval/results/estimator/` (all ignored) in the tree; confidentiality note.

## 6. Verification

```bash
source scripts/dev/env.sh
scripts/dev/check.sh
```
Offline scratch: run `build --limit 3` and `sample` / `run` with a fake LLM factory (flag `--fake-llm` allowed for dev only, never default) on a tiny synthetic CSV under `data/tmp/` (ignored). Confirm `git status` shows no files under `data/analogs/`, `data/eval/work/`, `data/eval/results/`.
