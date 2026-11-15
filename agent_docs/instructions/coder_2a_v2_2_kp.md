# Coder instructions — Stage 2a_v2, part 2: KpDocument fill + plain-text render + judge scaffolding

**Role:** @Coder · **Run order:** after part 1 → **this file** → @Tester `tester_2a_v2.md` (Phase 1). Part 3 Phase 2 later.  
**Plan:** `agent_docs/plans/stage_2a_v2.md` §§4–5,8–9  
**Contracts:** `kp_document.md`, `estimate_pipeline.md`, `scoring.md`  
**Sources:** `drafts/kp_samples/kp_json_rules.md`, `README.md`, `*/kp.json`, `render_kp_text.py`, sample `tz.md`  
**Rules:** `pd-boundary.mdc`, `llm-wrapper-design.mdc`, `paths-access.mdc`, `tooling.mdc`, `documentation.mdc`

**Run Mode:** sandbox for code; live judge smoke is Tester’s (escalation `all`). No jinja2 / no new deps. Port renderer with **stdlib** only.

**Hard rules**
- No LLM on final KP assembly — template only.
- No per-module hours / R-tables / analog rows / internal reasoning in any KpDocument string field.
- Risks: emit only if probable; empty → omit §4; ≤2–3 sentences per evidence/action.
- Judge task is **eval-only**; inputs = redacted TZ + rendered KP text; never internal Estimate hour dump.
- Do not edit `tests/` (Tester). Additive LLM tasks only.

---

## Acceptance criteria

1. Pydantic (or equivalent) `KpDocument` validates schema + length caps from `kp_json_rules.md`.
2. `proposal.render_kp_text(doc) -> str` matches behavior of draft `render_kp_text.py` (golden: sample `a|b|c/kp.json` → compare to `kp_rendered.txt` with normalized newlines); complex banner + disclaimers + omit empty risks/proposals/work_order.
3. Pipeline fill: `EstimateResult` → `KpDocument` (stack/stages/term/price/mode/contacts from code; IO/proposals from capped LLM slot task or deterministic extract from profile facts when LLM faked).
4. Risk gate: cosmetics-like fixture → at most medicine-adjacent when signal present; faces sample → complex mode + prefer no-new-biometrics variant when profile says so (seed rules).
5. CLI: `python -m dev.eval estimate --tz … --kp-out … --kp-text-out …` (names flexible) writes JSON + text for samples a/b/c under `data/tmp/` scratch.
6. Judge scaffolding: task YAML `estimate_kp_judge` + prompt; `dev/eval` subcommand `kp-judge` (or `judge-kp`) runs estimate→render→judge for a TZ list; writes `data/eval/results/kp_judge/<run_id>/` (scores JSON + metadata; **no raw PD**). Offline mode with `--fake-llm` returns canned scores.
7. Contacts from `content/site/contacts.md` (parse lightly) or mirrored config — no secrets.
8. `scripts/dev/check.sh` green; manuals; progress **`READY_FOR_TEST (2a_v2 Phase 1)`**.

---

## 1. `src/proposal/`

| Module | Content |
|---|---|
| `kp_schema.py` | KpDocument models + validators |
| `kp_fill.py` | map EstimateResult + slot texts → KpDocument |
| `kp_text.py` | `render_kp_text` (port draft) |
| `templates/` | optional plain-text template file if you avoid hardcoding all copy; HTML blank **unchanged** for S2b |

Do not require jinja2.

## 2. Risk gate

Implement filter using `config/estimator/risks.yaml` + profile signals / optional LLM applicability scores. Code drops below threshold. Never invent risks for «на всякий случай».

## 3. LLM tasks (additive)

| Task | Purpose |
|---|---|
| `estimate_kp_slots` | inputs, outputs, proposals (no ₽/hours); temperature 0 |
| `estimate_risk_score` (optional) | per catalog key applicability 0–1 + evidence quote |
| `estimate_kp_judge` | **dev/eval only**: scores `{clarity, correspondence, missing_items}` (0–5 or 0–1 — pick one, document) + short comments[]; schema-validated |

Judge system prompt: evaluate client KP vs TZ; ignore that you are an agent; do not ask for contacts; do not invent missing PD risks.

## 4. Fixtures handoff for Tester

Copy or mirror (tracked) TZ files into `tests/fixtures/estimator/kp_samples/{a,b,c}/tz.md` **without** confidential CSV text. Point README in fixtures to drafts for golden `kp.json` if needed. Coder may place copies; Tester owns assertions.

## 5. Docs

- architecture: KpDocument + render; judge is offline/live eval not runtime site path.
- configuration_guide: judge task YAML; kp CLI flags.
- quickstart: generate text KP for a file.
- `manuals/manual_testing.md`: owner HITL — run CLI on 2–3 own TZ, skim judge report (Tester fills checklist).

## Out of scope

Phase 2 clarifications/search; jinja2 HTML; API/SSE; T-1; weakening PD tests.
