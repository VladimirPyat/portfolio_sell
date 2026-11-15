# Stage 2a_v2 progress (append-only)

- 2026-11-15 INSTRUCTIONS_READY — see also `progress/stage_2a.md` same date. Instructions: `coder_2a_v2_0_cr001.md` → `coder_2a_v2_1_composer.md` → `coder_2a_v2_2_kp.md` → `tester_2a_v2.md`; Phase 2: `coder_2a_v2_3_phase2.md`. Plan: `plans/stage_2a_v2.md`.

- 2026-11-15 READY_FOR_TEST (2a_v2 part 0 EST-001) — files: src/estimator/input_prep.py, src/estimator/pipeline.py, src/core/settings.py, config/app.yaml, manuals/architecture.md, manuals/configuration_guide.md; scratch: data/tmp/est001_scratch.txt (pd_vectors in answers → redacted). Continue parts 1–2 before Tester.

- 2026-11-15 READY_FOR_TEST (2a_v2 Phase 1) — parts 0+1+2 done (not part 3).
  Part0 EST-001: src/estimator/input_prep.py + pipeline/settings/app.yaml caps; manuals.
  Part1 composer: config/estimator/{types,normalize_policy,risks}.yaml, config/pricing/units.yaml, rates R1–R4; src/estimator/{composer,research_stub}.py; src/pricing/{unit_hours,score_units,formatters}.py; product default composer via app.yaml (EstimateConfig field default legacy for old fixtures); CLI --pipeline/--verbose-hours/--kp-*.
  Part2 KP: src/proposal/{kp_schema,kp_text,kp_fill,contacts}.py; risks gate; estimate_kp_slots/judge YAML+prompts; kp-judge CLI; fixtures tests/fixtures/estimator/kp_samples/{a,b,c}; golden render a/b/c OK.
  Scratch: `uv run --locked python -m dev.eval estimate --tz data/tmp/tz_composer_scratch.txt --fake-llm --pipeline composer --kp-out data/tmp/kp_scratch.json --kp-text-out data/tmp/kp_scratch.txt`; `… kp-judge --tz-list tests/fixtures/estimator/kp_samples --fake-llm`.
  check.sh: ALL OFFLINE GATES GREEN (444 passed).
  Deviations: EstimateConfig.pipeline field default=legacy (tests); product default composer in app.yaml. Legacy type map faq_bot→chat_bot. Stack often synthetic until catalog rows. Phase1 questions from assumptions (impact_pct=0).
  Tester blockers: extend EST-001/composer/KP/judge coverage; integration tests still bare EstimateConfig→legacy — update for composer when ready. Part 3 (Phase 2 clarifications/research) not implemented.

- 2026-11-15 TEST_PASS (Phase 1) — offline check.sh 481 passed; EST-001 + composer/KP/judge offline; live estimate smoke + kp-judge a/b/c (run_id=phase1_live_20261115_112641, perms=all). Report: agent_docs/reports/test_stage_2a_v2.md. Phase 2 not in scope (part 3 not shipped).

- 2026-11-15 PHASE_A_DRAFT (estimator rewrite task) — see `progress/stage_2a_v2_estimator_rewrite.md` and `plans/stage_2a_v2_estimator_rewrite.md`. No Phase B instructions yet.

- 2026-11-15 INSTRUCTIONS_READY (estimator rewrite) — see `progress/stage_2a_v2_estimator_rewrite.md` and `instructions/coder_2a_v2_rw_*.md` + `tester_2a_v2_rw.md`.
