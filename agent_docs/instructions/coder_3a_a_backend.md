# Coder instructions — Stage 3a, part A: merge + chat API + mock estimate

**Role:** @Coder · **Run order:** this file **first** → `coder_3a_b_deploy_widget.md` → @Tester `tester_3a.md`  
**Plan:** `agent_docs/plans/stage_3a.md` (owner locks §2)  
**Contracts (binding):** `http_api.md`, `assistant.md` (S3a REFINED)  
**Rules:** `pd-boundary.mdc`, `paths-access.mdc`, `tooling.mdc`, `command-execution.mdc`, `documentation.mdc`  
(If `.cursor/` drafts not copied yet: `agent_docs/drafts/cursor_rules/rules/pd-boundary.mdc` + `tooling.mdc` are authoritative for no-`form_sent` / path split — **do not wait** for the copy.)

**Run Mode:** default allowlist + sandbox for code. Git merge may need `git_write` / user approval. **No** SSH to the VPS. **No** new packages (`pyproject.toml` / `uv.lock` untouched). Containers/compose local smoke → prefer owner or escalate once; recommend Cursor Run Mode **Auto-review** only if you must start Docker locally — switch back after.

**Hard rules**
- Never open/print `.env`. Use `.env.example` names only.
- Deletes: `mkdir -p .trash && mv <target> .trash/` — never `rm -rf`.
- Never merge `refactor/estimator-rewrite`.
- Chat process must **not** implement `/estimate`. Mock lives under `scripts/mock_estimate/` only (no `src/` imports of mock; mock does not import `src/`).
- No PD / raw user text / IP in logs. KB-miss JSONL = **miss** lines only (no `form_sent`).

---

## Acceptance criteria

1. `fix/cr001-llm-api` is merged into the working branch/`master` **before** feature commits of this part (or as the first commit of the stage). Rewrite branch untouched.
2. No `POST /chat/miss/{miss_id}/form_sent` route; assistant does not write `form_sent` JSONL markers; miss → lead prefill still returns `miss_id`.
3. `scripts/mock_estimate/` stdlib HTTP server on **8081** (`MOCK_ESTIMATE_PORT`); `POST /estimate` with `mode: "mock"` → canned body per `http_api.md`; bad mode → 400; CORS allowlist mirrors prod origins.
4. Prod config: `site_origin: https://www.agents-lab.ru`; `cors_origins` includes **both** `https://www.agents-lab.ru` and `https://agents-lab.ru`; `Settings.cors_origins` in prod returns that list (not single-origin collapse).
5. Prod profile ready for Caddy: `ip.source: trusted_proxy` with a sensible `trusted_proxies` placeholder/comment (loopback / docker bridge — document in YAML comment; owner may tighten on host).
6. Obsolete `form_sent` test assertions updated/removed so `scripts/dev/check.sh` is green after this part (minimal fixes only; new mock/CORS coverage → Tester).
7. Progress append `READY_FOR_TEST (part A)` when done.

---

## 0. Git — merge launch base first

1. Ensure clean working tree for the merge (stash or finish unrelated WIP with owner if needed).
2. Merge **`fix/cr001-llm-api`** into the current launch branch / `master` (owner may prefer a PR — follow their git preference; do not force-push).
3. Resolve conflicts favoring the fix branch for LLM/API files; re-run `source scripts/dev/env.sh && scripts/dev/check.sh` after merge.
4. **Do not** merge or delete `refactor/estimator-rewrite`.
5. Only after the merge is on the branch you will ship: continue with §§1–5.

---

## 1. Config — CORS both origins + proxy IP

**Files:** `config/app.yaml`, `src/core/settings.py` (and any CORS helpers).

Prod profile (exact origins — no trailing slash):

```yaml
prod:
  site_origin: "https://www.agents-lab.ru"
  cors_origins:
    - "https://www.agents-lab.ru"
    - "https://agents-lab.ru"
  ip:
    source: trusted_proxy
    trusted_proxies:
      # tighten on host; examples for local/docker Caddy
      - "127.0.0.1"
      - "::1"
    proxy_header: X-Forwarded-For
```

- Keep prod fail-fast: empty `site_origin` → `AppConfigError`.
- Change effective CORS: in **prod**, return the configured `cors_origins` list (must be non-empty and should include `site_origin`); do **not** collapse to `[site_origin]` only. Dev unchanged (`["*"]` or existing).
- Update unit tests that assumed prod CORS = single origin (minimal).
- `.env.example`: comment only if needed (no new secrets). No package installs.

---

## 2. Drop `form_sent` (chat process)

**Files (expected):** `src/api/chat.py`, `src/api/main.py`, `src/assistant/pipeline.py`, `src/assistant/misses.py`, related `__init__` / docs strings.

1. Remove route `POST /chat/miss/{miss_id}/form_sent` and request models.
2. Remove `mark_form_sent` / `write_form_sent` and any JSONL `{type: "form_sent", …}` writes.
3. Keep miss record `{type: "miss", …}` + `miss_id` on `feedback_form` responses.
4. `MissRegistry`: may remain for internal hygiene or be slimmed; **not** required for a form_sent binding. Optional: leave `chat.miss_registry_ttl_minutes` in config unused rather than a large settings refactor.
5. Fix/remove obsolete tests that call `form_sent` so offline gates pass (Tester will add explicit “route absent” coverage).

---

## 3. Mock estimate — `scripts/mock_estimate/`

**New folder (approved):** `scripts/mock_estimate/` · purpose: thin canned `POST /estimate` · writer @Coder · **tracked** · no `.gitignore` needed for source.

Suggested layout:
- `scripts/mock_estimate/server.py` — stdlib `http.server` (or equivalent) listening `127.0.0.1:$MOCK_ESTIMATE_PORT` (default **8081**).
- Optional `README` not required; behaviour documented in manuals in part B.

Behaviour per `http_api.md` § `POST /estimate`:
- `POST /estimate` + JSON `{mode:"mock", tz_text?, session_id?}` → **200** canned:
  ```json
  {"mode":"mock","message":"<Russian demo copy>","cta":{"path":"/lead.html","label":"Оставить заявку"}}
  ```
- Missing/other `mode` → 400 `{error:"unsupported_mode"}`; bad JSON → `invalid`; overlong `tz_text` (cap e.g. 4000) → `too_long`.
- `OPTIONS` / CORS: reflect allowlist — at least both prod site origins; for local smoke, also allow `*` or `http://127.0.0.1:*` via env `MOCK_CORS_ORIGINS` (comma-separated) defaulting to the two prod URLs plus common localhost if useful.
- Logs: method, path, status, duration only — never body, never IP.
- `GET /health` on mock optional (`{status:"ok"}`) — nice for compose; not required by public Caddy if unused.
- Entry: `python scripts/mock_estimate/server.py` from repo root (document exact command).

Do **not** put estimate routes into `src/api/`.

---

## 4. Chat process hygiene

- Docstrings / module comments: drop `form_sent` mentions.
- Access-log middleware still metadata-only; uvicorn `--no-access-log` unchanged in `scripts/dev/run.sh`.
- Ensure `/estimate` is **not** registered on the FastAPI app (404 if hit directly on :8080 — correct; public path is Caddy→mock).

---

## 5. Verify (part A)

```bash
source scripts/dev/env.sh
scripts/dev/check.sh
# local mock smoke (no Docker required):
python scripts/mock_estimate/server.py &
# curl POST http://127.0.0.1:8081/estimate with mode mock → canned JSON; then stop the process
```

Append to `agent_docs/progress/stage_3a.md`: `READY_FOR_TEST (part A)` with short notes (merge SHA, form_sent removed, mock path/port).

---

## Out of scope (part A)

Dockerfile/Caddy/widget/`ai_landing`/`manuals` → **part B**. VPS DNS/SSH → owner. Real KP. New dependencies.
