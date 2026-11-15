# Stage 2a_v2 estimator rewrite progress (append-only)


- 2026-11-15 PHASE_A_DRAFT — plan `plans/stage_2a_v2_estimator_rewrite.md`; system_design estimator package layout; contracts `estimate_pipeline.md` / `project_profile.md` + index refined (behavior unchanged). Awaiting owner ✅ for Phase B instructions.

- 2026-11-15 PHASE_A_AMENDED — reconciled with `reports/code_review_002_estimator.md` (PARTIAL rewrite; domain←application←adapters; retain/adapt/discard assets; EST2-001…005 must-fix; migration 0–6). Hygiene CR-002 / `fix_cr002_estimator_quality.md` folded. Plan + system_design + estimate_pipeline/index updated. Awaiting owner ✅ (open questions refreshed).

- 2026-11-15 PHASE_A_AMENDED² (Config SSOT) — owner three layers (categories+is_rejected / components / units+rates) + supporting catalogs; DomainCatalog + PromptBuilder; forbid MD rule parse and business catalogs in code. Plan §8 rewritten; system_design estimator note synced. Open questions trimmed (§9). Awaiting owner ✅.

- 2026-11-15 PHASE_A_AMENDED³ — lock: `config/llm/` = providers/infra only; estimate scenario bindings → `config/estimator/tasks/`; migrate estimate_* out of llm/; blocks/items discard with legacy; assistant_* stay until separate decision. Plan §8.3a + §9 refreshed; system_design llm note; paths-access draft Project folders; llm_layer open-point note. Awaiting owner ✅.

- 2026-11-15 PHASE_A_LOCKS — owner LOCKED Q2 (EST2 first), Q4 (estimate+run_estimate aliases), Q7 (allowed_categories: all sentinel; empty=none), Q9 (separate rates.yaml), Q11 (draft backend-coding + per-module hygiene in coder instructions). OPEN: Q1 (tree, next), Q3 legacy/.trash discussion, Q5 KP, Q6 modules/slots, Q8 modality×mode, Q10 assistant tasks. Phase B still deferred. Plan §9 rewritten.

- 2026-11-15 PHASE_A_LOCK Q1 — Simplified A: domain/application/adapters; merge enums+dataclasses into domain/models (few files); no src/estimator/contracts/ (agent_docs/contracts only); no ownership of pricing/analogs/proposal schemas; legacy/ only if Q3. §5 + §9 + system_design updated. Next discuss Q3. Phase A not closed; no Phase B.

- 2026-11-15 PHASE_A_LOCK Q3 — legacy: quarantine whole current src/estimator → legacy/ first; rewrite beside; read legacy as examples only (no domain import); exit mv legacy/ → .trash/ (normalize .trash not thrash). §5.1 reusable patterns (description only). §7.0 mechanic. Remaining OPEN: Q5 (next), Q6, Q8, Q10. No Phase B; no src moves yet.

- 2026-11-15 PHASE_A_LOCK Q5 — KP fill/render B: outside estimator only (dev.eval / future api). Estimator returns typed estimate + risks/questions; no proposal adapter in package. Next Q6 modules/kp_slots. No Phase B.

- 2026-11-15 PHASE_A_LOCK Q6 — implement estimate_modules (gated complexity/unmatched; ≤1–2 catalog extras; separate LLM) + estimate_kp_slots (mandatory texts → kp_inputs; fill still outside per Q5). Tasks under config/estimator/tasks/; PromptBuilder. Next Q8. No Phase B.

- 2026-11-15 PHASE_A_LOCK Q8 — modality+mode on each category row (no type_matrix.yaml); flat catalogs CSV|YAML → same DomainCatalog; prefer categories.csv; nested stay YAML. Last OPEN: Q10 assistant/smoke tasks. No Phase B.

- 2026-11-15 PHASE_A_READY_FOR_OWNER_APPROVAL — Q10 LOCKED: config/assistant/tasks/ (assistant+smoke); config/estimator/tasks/ (all estimate_* incl judge/prelabel); config/llm/ providers only. All Phase A open Qs closed. Awaiting owner ✅ for Phase B instructions. No coder/tester instructions written yet.

- 2026-11-15 PROCESS_LOCK git — fix/cr001-llm-api: no merge to master now; review vs contracts (llm_layer, http_api); merge after estimator rewrite. Rewrite on dedicated branch refactor/estimator-rewrite (or fix/estimator-rewrite); WIP moves there at Phase B start. Plan §13. Phase B instructions still NOT written — awaiting explicit owner go-ahead («переходи к Фазе Б»).

- 2026-11-15 INSTRUCTIONS_READY — Phase B: coder_2a_v2_rw_0_freeze_goldens → rw_1_correctness → rw_2_domain_ports → rw_3_prompts_legacy → tester_2a_v2_rw. Plan stage_2a_v2_estimator_rewrite.md §11. Draft backend-coding.mdc under drafts/cursor_rules. Branch refactor/estimator-rewrite (parent creates). Do not merge fix/cr001-llm-api. First coder file: coder_2a_v2_rw_0_freeze_goldens.md.
