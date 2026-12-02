# Rule drafts — copy into `.cursor/` (owner)

Drafts are full files based on the current `.cursor/rules/*.mdc` with stage diffs.

| Draft | Source | Change | State |
|---|---|---|---|
| `rules/pd-boundary.mdc` | masterplan **v1.5** / S3a | D-004 exception = redacted KB-miss only; **no** `form_sent` (D-031); context D-022…D-032 | **pending** (S3a Phase A) |
| `rules/tooling.mdc` | masterplan **v1.5** / S3a | Caddy path split `/chat*` vs `/estimate*`; mock run command; chat App row notes | **pending** (S3a Phase A) |
| `rules/paths-access.mdc` | stage 2a + 2a_v2 + **S3a** | prior estimator folders; **+** `scripts/mock_estimate/` row; EU Caddy note | **pending** |

**S3a note:** copying these into `.cursor/` is **not** a launch blocker. Full rule/legal re-audit is deferred until thin launch works (owner extras). Prefer smoke/HITL first; merge drafts when convenient.

Review the diff, then copy from the repo root:

```bash
cd /work/portfolio_sell
diff -u .cursor/rules/pd-boundary.mdc agent_docs/drafts/cursor_rules/rules/pd-boundary.mdc
diff -u .cursor/rules/tooling.mdc agent_docs/drafts/cursor_rules/rules/tooling.mdc
diff -u .cursor/rules/paths-access.mdc agent_docs/drafts/cursor_rules/rules/paths-access.mdc
# after review:
cp agent_docs/drafts/cursor_rules/rules/pd-boundary.mdc .cursor/rules/pd-boundary.mdc
cp agent_docs/drafts/cursor_rules/rules/tooling.mdc .cursor/rules/tooling.mdc
cp agent_docs/drafts/cursor_rules/rules/paths-access.mdc .cursor/rules/paths-access.mdc
```

After copying, the drafts may be moved to `.trash/`.
