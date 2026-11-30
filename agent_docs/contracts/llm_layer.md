# Contract: llm layer

Status: REFINED in stage 1 (Planner 2026-10-31) · open-point note estimator rewrite Phase A 2026-11-15 · was REFINED in stage 0 · pattern → `llm-wrapper-design`

Changelog:
- S0: Qwen **flash** + **plus** registered; model choice **only via task YAML** / `providers.yaml` (never hardcoded in app logic). Live smoke ≥1 Qwen.
- S1 fix (BugFixer 2026-11-01, F1/F3 of `reports/test_stage_1.md`): task YAML key `timeout_s` (per-request timeout, default 30 s, must be > 0); SDK-internal retries off (`max_retries=0`) so one step makes at most `retries` HTTP calls; `assistant_answer` → prompt `assistant_answer_v2.md` (VPN / bypass questions always answered with the lawful reply); v1 kept.
- **S1**: multi-message call (system + history window + current) with optional JSON-object output; one repair attempt on schema failure owned by the caller (`assistant`); task YAMLs `assistant_classify` + `assistant_answer` with versioned prompts; prompt version exposed for logs; optional `openai` provider entry (model id from the owner).

## Purpose
One entry point for every model call and web search; provider switch by config only.

## Input
- Task name → task YAML (provider, model, temperature, retries, `timeout_s` (per HTTP request, default 30), max_tokens, prompt file + version, `response_format: text|json_object`).
- Messages (already redacted by guard): `[{role: system|user|assistant, content}]`; the client prepends the task system prompt.

## Output
- `LlmResponse{text, model, provider, prompt_version, prompt_tokens, completion_tokens, total_tokens, latency_ms}`; for `json_object` tasks the caller parses / validates `text` (pydantic) and may call once more with a repair message.
- Search hits `{title, url, snippet}` when enabled (not used in S1).

## Errors
Missing key / bad task YAML / missing prompt → `LlmConfigError` at engine create; in `APP_ENV=prod` also fail-fast at app startup (`require_tasks_ready`). Transient (5xx, 429, connection, timeout after `timeout_s`) → `retries` attempts in total (SDK retries disabled) then `LlmTransportError` / alias `LlmUnavailable` (api → `provider_unavailable`). Permanent provider 4xx (except 429) → `LlmProviderRejected`; invalid structured output after repair → `LlmResponseInvalid` (both api → `internal`). Logs: sizes, tokens, latency, task, model, prompt version, error `code` — never message bodies.

## Tasks (S1)
| Task YAML | Prompt | Output | Start model |
|---|---|---|---|
| `config/llm/assistant_classify.yaml` | `src/llm/prompts/assistant_classify_v1.md` | `json_object` (schema → `assistant.md`) | `qwen` flash (low temperature, small max_tokens) |
| `config/llm/assistant_answer.yaml` | `src/llm/prompts/assistant_answer_v2.md` (v1 kept) | `json_object` | `qwen` flash |
Switching a step to OpenAI = add `openai` to `providers.yaml` (base_url, model id, `OPENAI_API_KEY`) and edit the task YAML; no code change. Model comparison / token optimisation → later eval stage.

## Success check
Offline: mocked transport (respx) — multi-message order, JSON mode flag passed, retries, `LlmUnavailable`, no bodies in logs. Live: S1 scenario set via `test_live.sh`.

## Open points
OpenAI model id + key availability (owner); provider JSON-mode support verified at implement time (fallback: instruct JSON in prompt + strict parse); native search (S2).
- **Estimator rewrite Phase A Q10 LOCKED (2026-11-15):** `config/llm/` = providers (+ shared defaults) only. Estimate tasks → `config/estimator/tasks/`; assistant + smoke → `config/assistant/tasks/`. Table paths above are **legacy until Phase B migration**; see `plans/stage_2a_v2_estimator_rewrite.md` §8.3a / §9.
