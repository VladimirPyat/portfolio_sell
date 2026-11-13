---
name: estimate-effort
description: >-
  Estimate hours actually spent on a project from Cursor chat history (prompt timestamps,
  agent tool calls, edited files) plus an optional terminal activity log, then split the
  hours by project components using the architecture doc. Use when the user asks how much
  time a project took, wants an effort / labor report (трудозатраты, сколько часов ушло),
  or wants hours broken down by module.
disable-model-invocation: true
---

# Estimate effort

Two commands. Command 1 is a pure script (no agent reasoning needed). Command 2 needs the agent
only when `components.json` is missing or must be rewritten; re-apply is a script.

`SKILL_DIR` = `~/.cursor/skills/estimate-effort`. Scripts are stdlib-only Python >= 3.10.
Run them from the project root with `python3`.

## Command 1 — time (one project)

```bash
python3 ~/.cursor/skills/estimate-effort/scripts/effort_time.py
```

Writes `effort.json` and `effort_report.md` to `.effort/` (override with `--out`). Show the user
`effort_report.md`.

Model ("dirty" time — includes short thinking breaks and waiting for the agent):
- Events: user prompts (`<timestamp>` in each prompt), agent work per prompt, subagent runs,
  terminal events in the project dir.
- Agent work per prompt: last turn of a chat ends at the transcript mtime (if within 3 h);
  otherwise `30 s + calls × per_call`, calibrated on subagent runs; never later than the next
  prompt of the chat.
- Agent work counts up to `--agent-cap-min` (30) per run; longer runs are capped.
- Idle from one event to the next ≤ `--idle-min` (30) counts as work; longer is a break.
- Sessions with prompts get `--lead-min` (5) before and `--tail-min` (10) after.
- Parallel chats are merged on one timeline (not summed).
- Each counted minute is owned by the latest prompt in its session; terminal-only time is
  "unattributed".

Options: `--project`, `--transcripts`, `--activity`, `--since/--until YYYY-MM-DD`,
`--idle-min`, `--agent-cap-min`, `--lead-min`, `--tail-min`, `--per-call-sec`.
`--since/--until` select sessions by start date.

## Command 2 — split by components (one project)

1. Ensure `.effort/effort.json` exists (command 1).
2. Path summary (do **not** read transcripts or `effort.json` turns yourself):
   ```bash
   python3 ~/.cursor/skills/estimate-effort/scripts/effort_split.py paths .effort/effort.json
   ```
3. Read the architecture doc: first that exists of `architecture.md`,
   `agent_docs/plans/system_design.md`, `docs/architecture*`, `README.md`.
4. Write `.effort/components.json` (format: `components.example.json` in `SKILL_DIR`):
   - Ordered `{name, globs}`; first match wins; `fnmatch` (`*` crosses `/`).
   - Names from the architecture doc, in the user's language ("Модуль: …").
   - Module-specific tests/configs/docs before generic "Тестирование".
   - Service phases: "Анализ задачи, выбор архитектуры", "Планирование этапов",
     "Создание структуры и правил агентов", "Документация".
5. Apply:
   ```bash
   python3 ~/.cursor/skills/estimate-effort/scripts/effort_split.py apply .effort/effort.json .effort/components.json
   ```
6. If "Прочее (не сопоставлено)" > ~5 %, extend rules and re-apply. Show `effort_split.md`.

If `.effort/components.json` already exists and the layout has not changed much, skip steps 3–4
and only re-apply (or use `effort_projects.py split` for all projects).

Optional key in `components.json`: `"extra": [{"name": "…", "effort": "../other/.effort/effort.json"}]`
or `"min": N` — adds a fixed / imported row (e.g. a deleted precursor project).

## All projects

Workspace mirror: `agent_docs/drafts/proj_data/` (gitignored). Holds `projects.json`, doc copies
for the agent, and an `effort/` mirror. **Canonical** reports live in each repo's `.effort/`.

In `portfolio_sell` this folder is the hub for historical effort used by the estimator — prefer
running all multi-project commands from that repo. Operator cheat-sheet (Russian):
`agent_docs/drafts/proj_data/README.md`.

```bash
S=~/.cursor/skills/estimate-effort/scripts
P='--base /home/<user>/.cursor/projects'   # pass explicitly so boundary hooks see the path
```

### Update cycle (no hand-editing of project lists)

1. **scan** (agent ok if `~/.cursor/projects` is allowlisted):
   ```bash
   python3 $S/effort_projects.py $P scan
   ```
   Merges into `projects.json`: updates chats/prompts/root/period; **preserves `skipped`** and
   `note`. New projects appear with `skipped: false`. Gone folders stay with `present: false`.
2. **skip** junk once (then forgotten on every later scan):
   ```bash
   python3 $S/effort_projects.py skip pdf_test vine_base portfolio …
   ```
3. **docs** — **user runs** (reads other repos):
   ```bash
   python3 $S/effort_projects.py docs
   ```
4. **time** — **user runs** if writing into other repos' `.effort/`; agent can still refresh the
   mirror only:
   ```bash
   python3 $S/effort_projects.py time          # optional: --idle-min 45
   python3 $S/effort_projects.py publish       # mirror → <root>/.effort/ (user)
   ```
5. **split**:
   - First time / big layout change: agent writes `proj_data/<name>/effort/components.json` from
     the copied docs + `paths` summary, then user (or agent on the mirror) runs:
     ```bash
     python3 $S/effort_projects.py split
     python3 $S/effort_projects.py publish
     ```
   - Later updates: only `time` + `split` + `publish` — no agent, as long as `components.json`
     still matches the tree.
   - `split` ends with **rollup**: writes `proj_data/components_catalog.json` — the final artifact
     for the estimator (per-project component lists; modules differ → JSON, not one shared table).
     Re-run alone: `python3 $S/effort_projects.py rollup`.

`pull` copies `<root>/.effort/` → mirror when the agent needs to read canonical files without
opening other repos.

Active = `skipped` is not true. Skipped projects are omitted from docs/time/split/summary; their
on-disk `.effort/` (if any) is left alone so another project's `extra.effort` can still reference
them.

## Terminal activity log (optional, one-time setup by the user)

1. Source `scripts/activity_hook.sh` from `~/.bashrc` (or paste it). Logs
   `epoch<TAB>s|p<TAB>cwd` to `~/.local/state/cursor-effort/activity-YYYY-MM.tsv` — never the
   command text. Only from the moment it is enabled.
2. If the project has a workspace-boundary hook, allowlist
   `/home/<user>/.local/state/cursor-effort`. Never bypass a hook deny.

## Privacy

Outputs: timestamps, counts, project-relative paths only — never prompt/command text or file
contents. Paths outside the project → `<external>/<basename>`, ignored by the split.

## Limits

Invisible: manual editor edits, browser / other apps without prompts or terminal commands.
Prompt timestamps have minute precision. Agent run lengths are estimates — see «Источники» in
the report.
