# Rule drafts v1.4 — copy into `.cursor/` (owner)

Source: masterplan v1.4 (APPROVED amended, 2026-11-01). Drafts are full files based on the current `.cursor/rules/*.mdc` with minimal diffs.

| Draft | Change |
|---|---|
| `rules/pd-boundary.mdc` | item 2: KB-miss exception (redacted question + `form_sent`, 30 d, EU, no IP / hash / linkage beyond `miss_id`); items 3–4: no raw IP or IP hash in any log incl. access logs; new item 9: policy + widget disclose the chat data flow (D-029); constraints 1, 4 |
| `rules/tooling.mdc` | App row: `--no-access-log`, single worker; Database row: in-memory sessions + KB-miss JSONL |

Review the diff, then copy from the repo root:

```bash
cd /work/portfolio_sell
diff -u .cursor/rules/pd-boundary.mdc agent_docs/drafts/cursor_rules/rules/pd-boundary.mdc
diff -u .cursor/rules/tooling.mdc agent_docs/drafts/cursor_rules/rules/tooling.mdc
cp agent_docs/drafts/cursor_rules/rules/pd-boundary.mdc .cursor/rules/pd-boundary.mdc
cp agent_docs/drafts/cursor_rules/rules/tooling.mdc .cursor/rules/tooling.mdc
```

After copying, the drafts may be moved to `.trash/`.
