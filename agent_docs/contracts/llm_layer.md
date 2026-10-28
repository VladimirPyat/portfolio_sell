# Contract: llm layer

Status: DRAFT (Architect v1) · pattern → `llm-wrapper-design`

## Purpose
One entry point for every model call and web search; provider switch by config only.

## Input
- Task name → task YAML (provider, model, temperature, retries, prompt file + version, output schema, allowed tools).
- Messages (already redacted by guard), optional tool set (web search).

## Output
- Text, or an object validated against the task's output schema.
- Usage metadata: provider, model, prompt version, tokens, latency (for logs; no message content).
- Search: list of `{title, url, snippet}` from Serper or provider-native search.

## Errors
Missing key of the selected provider → fail at start. Transient errors → retries, then a typed error the api maps to `provider_unavailable`. Schema violation → one repair attempt, then error.

## Success check
Live smoke per configured provider; offline tests with mocked transport.

## Open points
Which providers support native search through the OpenAI-compatible API (S0 spike); per-task search call cap (S3).
