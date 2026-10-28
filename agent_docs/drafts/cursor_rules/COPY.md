# How to apply Cursor rule drafts (human)

Drafts live here because `.cursor/` is read-only for agents.

## Copy (after you review)

```bash
cd /work/portfolio_sell

# Replace SSOT tables for this project
cp agent_docs/drafts/cursor_rules/rules/paths-access.mdc .cursor/rules/paths-access.mdc
cp agent_docs/drafts/cursor_rules/rules/tooling.mdc .cursor/rules/tooling.mdc

# New / updated rules
cp agent_docs/drafts/cursor_rules/rules/landing-site.mdc .cursor/rules/landing-site.mdc
cp agent_docs/drafts/cursor_rules/rules/pd-boundary.mdc .cursor/rules/pd-boundary.mdc
cp agent_docs/drafts/cursor_rules/rules/documentation.mdc .cursor/rules/documentation.mdc

# New skill
mkdir -p .cursor/skills
cp -r agent_docs/drafts/cursor_rules/skills/package-landing-case .cursor/skills/
```

## Keep as-is (do not rewrite)

Process rules kept as-is except `documentation` (replaced by draft above): `invariants`, `command-execution`, `agent-delegation`, `masterplan`, `planner-instructions`, `review-*`, `bugfix`, `backend-*`, `llm-wrapper-design`.

Optional later: tighten `llm-wrapper-design.mdc` task-name examples (assistant / classify / estimate) in a small draft when S0 starts — not required to copy now.

## Prune

No `frontend-*.mdc` present in `.cursor/rules/` for the old catalog `src/web` — nothing to move to `.trash/` for now.

## Already applied outside drafts

Root `.gitignore` updated: ignore `ai_landing/`, `docs/**/*.csv`, `.cache/`, analog/eval runtime dirs.
