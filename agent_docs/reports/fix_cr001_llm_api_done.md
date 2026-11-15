# CR-001 LLM + API remediation — done note

**Branch:** `fix/cr001-llm-api`  
**Worktree:** `.cache/worktrees/fix-cr001-llm-api`  
**Base HEAD:** clean `master` at branch creation (no estimator WIP)  
**Merge:** not merged to master (by design)

## Landed

| Ticket | Result |
|--------|--------|
| LLM-001 | `src/llm/` split: `ports`, `errors`, `config`, `prompts`, `adapter`, `factory`, `structured`; shims `client.py` / `registry.py` |
| LLM-002 | Taxonomy `LlmConfigError` / `LlmTransportError` (`LlmUnavailable`) / `LlmProviderRejected` / `LlmResponseInvalid`; prod `require_tasks_ready`; API maps only transport → 503 |
| CORE-001 | Backend `core.secret_file` + Settings `.env` checks; RU `envfile.py` mode/symlink; diagnostics path+reason only |
| LLM-003 | Russian docstrings on public LLM APIs |
| LLM-004 | `llm.structured` helper; assistant wired; **estimator absent on clean HEAD** — wire when estimator lands |
| API-002 | `chat_turn` with `outcome` success/failure; privacy tests extended |
| API-001 | Safe hooks only (`trusted_proxy` needs proxies; prod `direct` warns); owner topology → `BLOCKED.md` |
| WEB-001 | **Deferred** (not small / out of requested scope) |

## Tests

`scripts/dev/check.sh` → ALL OFFLINE GATES GREEN (388 passed, 20 deselected live/live_mail).

## Owner follow-ups

1. Decide EU reverse-proxy topology → finish API-001 (`BLOCKED.md`).
2. Later branch: estimator CR tickets + wire `call_json_with_repair` there (LLM-004 note).
3. Optional WEB-001: generate widget runtime/copy from SSOT.
