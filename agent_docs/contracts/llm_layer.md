# Contract: llm layer

Status: REFINED in stage 0 (Planner 2026-10-30) · pattern → `llm-wrapper-design`

Changelog:
- Qwen **flash** + **plus** registered; model choice **only via task YAML** / `providers.yaml` (never hardcoded in app logic).
- Intent: smoke + assistant → flash; ТЗ/КП analysis → plus (S2+). Exact API id strings verified at implement time (`qwen-flash` / `qwen-plus` placeholders until then).
- Live smoke ≥1 Qwen (accepted).

## Purpose
One entry point for every model call and web search; provider switch by config only.

## Input
- Task name → task YAML (provider, model, temperature, retries, prompt file + version, output schema, allowed tools).
- Messages (already redacted by guard), optional tool set (web search).

## Output
- Text or schema-validated object; usage metadata (no message content in logs).
- Search hits `{title, url, snippet}` when enabled (S0 stub OK).

## Errors
Missing key of selected provider → fail at start. Transient → retries then typed error. Schema violation → one repair then error.

## S0 defaults
- Provider: `qwen` (`QWEN_API_KEY`).
- Models in config: placeholders `qwen-flash`, `qwen-plus` (coder verifies against provider docs or allowlisted project config).
- Task intent: `smoke_chat` → flash; future `assistant` → flash; future estimate-pipeline tasks → plus.

## Success check
Live smoke for smoke-task model; offline mocked transport tests.

## Open points
Verify exact model id strings; native-search spike optional; search caps S2/S3.
