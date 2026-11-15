# Coder instructions — Stage 2a, part 1: stack research + stack catalog draft

**Role:** @Coder · **Run order:** this file → owner review → `coder_2a_2_core.md` (may start in parallel with the draft catalog) → `coder_2a_3_data.md` → @Tester `tester_2a.md`
**Plan:** `agent_docs/plans/stage_2a.md` (§5 decisions 4, 5, 7, 8; §9)
**Contracts (binding):** `estimate_pipeline.md` §Stack, `project_profile.md` (derived fields), `scoring.md` (catalog block kinds / item keys)
**Rules:** `paths-access.mdc` (`config/estimator/` row — owner ✅ 2026-11-01, draft `agent_docs/drafts/cursor_rules/rules/paths-access.mdc`), `tooling.mdc`, `invariants.mdc`, `pd-boundary.mdc`

**Run Mode:** default allowlist + sandbox. Web research through the agent's web search / fetch tools (not shell downloads). No installs, no code in `src/`, no LLM provider calls.

**Hard rules**
- Read-only sources outside the repo: `/work/portfolio` (owner projects), `/work/ai_price_count` (reference prompts / КП) — both in the workspace allowlist. Nothing else outside the workspace.
- Do not open `docs/output.csv` for this task (not needed; confidential).
- Only Python and TypeScript stacks (D-032 draft). No options that need a GPU unless the condition is `deployment = on_prem_gpu`.
- Proportional, not perfect (owner): prefer the simplest option that works for the stated load / PD / latency; heavy options only behind explicit conditions.

---

## Acceptance criteria

1. `agent_docs/drafts/stack_research_2026.md` exists and covers **every** block kind and item key of the `scoring.md` catalog (`input_channel` … `deployment`), plus cross-cutting choices: LLM access (`cloud` / `ru_cloud` / local), orchestration (`none` / simple pipeline / LangGraph), retrieval (in-prompt / simple index / LlamaIndex + Qdrant), classic NLP vs LLM classification, interface stacks (bot frameworks, HTML templates vs React / TypeScript SPA), storage.
2. For each option: what it is (one line), **when it fits** (profile conditions: `load_level`, `pd_level`, `deployment`, `latency_tier`, `accuracy_tier`, `retrieval_size`, `interface_final`), **when not** (proportionality note), status in 2026 (maintained, licence, RU availability for services), 1–3 source links checked during research.
3. Owner-project evidence: a short table «owner case → profile → stack actually used» from `/work/portfolio` (only public / non-NDA facts; case names, no client data).
4. `config/estimator/stack_catalog.yaml` drafted per the schema below; header comment `# status: draft — owner review pending` until the owner approves.
5. Client-tech patterns: at least «RAG / векторная база» on a tiny corpus → `alternative`; LangChain / CrewAI / AutoGen named by the client → verdict rules; non-Python / TS language required → `constraint` (gate handled by profile rules, catalog only holds the note key).
6. Append `STACK_RESEARCH_READY` to `agent_docs/progress/stage_2a.md` (one line: files, counts of entries / options, open questions for the owner).

## 1. Research note structure (`agent_docs/drafts/stack_research_2026.md`, English, owner-readable)

1. Principles (proportionality, Python / TS only, RU cloud for ordinary PD, GPU rule).
2. Owner cases table (§AC 3).
3. Per block kind: options table (option · fits when · not when · status · sources).
4. Cross-cutting choices (§AC 1).
5. Mismatches between the reference prompts (`/work/ai_price_count/src/agents/prompts/architect.md`) and 2026 practice, if any.
6. Open questions for the owner.

Starting points to verify (not a fixed list — confirm current status, add better ones): aiogram / MAX bot API; FastAPI; Jinja2 + HTMX vs React / Next.js (TypeScript); scikit-learn / small BERT-class models (e.g. rubert-tiny family) vs LLM API for classification; Tesseract / PaddleOCR / cloud OCR / VLM for documents; Whisper family (faster-whisper) vs cloud ASR (Yandex SpeechKit, SaluteSpeech) vs realtime voice frameworks; YOLO-family / OpenCV / VLM for vision; YandexGPT / GigaChat / Qwen / OpenAI API access; vLLM / llama.cpp for local LLM; LangGraph; LlamaIndex; Qdrant / pgvector / BM25; PostgreSQL / SQLite; Docker on VPS; basic monitoring.

## 2. `config/estimator/stack_catalog.yaml` schema

```yaml
# status: draft — owner review pending
version: 1
rationales:                      # rationale_key -> short Russian sentence for the КП (S2b)
  in_prompt_small_corpus: "База знаний небольшая — помещаем её в контекст модели, отдельная векторная база не нужна."
entries:                         # first matching entry per (block_kind, item_key) wins
  - block_kind: knowledge
    item_key: tiny               # or "*" for any item of the kind
    when: {}                     # profile conditions, AND; values may be lists (any-of)
    options:                     # 1 or 2 ("либо / либо")
      - {stack_key: in_prompt_context, title_ru: "Контекст модели (без векторной БД)", rationale_key: in_prompt_small_corpus}
  - block_kind: understanding
    item_key: classify_binary
    when: {rules_clarity: clear}
    options:
      - {stack_key: sklearn_classic, title_ru: "Классический NLP (scikit-learn)", rationale_key: classic_nlp_enough}
      - {stack_key: llm_api_classify, title_ru: "LLM по API", rationale_key: llm_if_fuzzy}
client_tech:                     # client-named tech -> verdict rule
  - pattern: [rag, "векторн"]
    when: {retrieval_size: tiny}
    verdict: alternative
    note_key: rag_not_needed_tiny
```

Allowed `when` keys = derived profile fields and facts from `project_profile.md` (`deployment`, `load_level`, `pd_level`, `latency_tier`, `accuracy_tier`, `retrieval_size`, `interface_final`, `rules_clarity`, `task_types.primary`). Every item key from the scoring catalog has at least one entry (a `when: {}` fallback). `stack_key` values are stable identifiers (snake_case); `title_ru` is client-facing.

## 3. Verification

- Self-check script not required; @Coder of part 2 validates the YAML against the schema in code.
- `scripts/dev/check.sh` stays green (no code changes expected).
- Report to the owner in the progress line: what to review first (options behind GPU / on-prem conditions, RU-cloud services, interface stacks).
