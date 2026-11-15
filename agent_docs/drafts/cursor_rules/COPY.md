# Rule drafts — copy into `.cursor/` (owner)

Drafts are full files based on the current `.cursor/rules/*.mdc` with minimal diffs.

| Draft | Source | Change | State |
|---|---|---|---|
| `rules/pd-boundary.mdc` | masterplan v1.4 | KB-miss exception, no IP in logs, disclosure D-029 | applied (identical to `.cursor/`) |
| `rules/tooling.mdc` | masterplan v1.4 | `--no-access-log`, single worker; in-memory DB row | applied (identical to `.cursor/`) |
| `rules/paths-access.mdc` | stage 2a + 2a_v2 (2026-11-15) | `config/estimator/` (types/risks/policy); `config/pricing/` units note; `data/estimator/rule_drafts/` ignored; `data/eval/results` kp_judge note | **pending** |

Review the diff, then copy from the repo root:

```bash
cd /work/portfolio_sell
diff -u .cursor/rules/paths-access.mdc agent_docs/drafts/cursor_rules/rules/paths-access.mdc
cp agent_docs/drafts/cursor_rules/rules/paths-access.mdc .cursor/rules/paths-access.mdc
```

After copying, the drafts may be moved to `.trash/`.
