# Coder instructions — Stage 3a, part B: deploy files + widget + manuals

**Role:** @Coder · **Run order:** after `coder_3a_a_backend.md` → then @Tester `tester_3a.md`  
**Plan:** `agent_docs/plans/stage_3a.md` §2–4  
**Contracts:** `http_api.md` (chat + mock estimate + CORS both origins), `lead_form.md` (unchanged handler)  
**Rules:** `landing-site.mdc`, `pd-boundary.mdc`, `paths-access.mdc`, `tooling.mdc`, `documentation.mdc`

**Run Mode:** sandbox for edits. **Owner** runs DNS, VPS compose, Caddy cutover — agents **do not** SSH or create DNS. If you need local `docker compose` smoke: ask for escalation / Auto-review once, then switch back. No new npm/Python packages.

**Hard rules**
- Never open/print `.env` or hosting credentials.
- Repo `Caddyfile` / `compose.yaml` must be **owner-operable** and able to **coexist** with other host upstreams (document old demos → port **8088** as example).
- Do not merge `refactor/estimator-rewrite`.
- Widget never collects contacts; no `form_sent` EU call after lead ok.

---

## Acceptance criteria

1. Root `Dockerfile`, `compose.yaml`, `Caddyfile` exist: public host `api.agents-lab.ru`; `/chat*` + `/health*` → chat:8080; `/estimate*` → mock:8081; TLS via Caddy; no client IP in log formats we control; comments for coexisting demos (e.g. `:8088`).
2. Widget: prod-oriented docs + bundle `--api-base https://api.agents-lab.ru`; repo `config.js` may keep localhost for local dev — bundle/prod path sets API URL; «Оценить ТЗ» calls `POST /estimate` `{mode:"mock"}` and shows canned `message` (+ CTA); failures → friendly text + lead CTA.
3. `lead_form.js`: after lead `{ok:true}`, clear miss `sessionStorage` only — **no** fetch to `/chat/miss/.../form_sent`.
4. `dev/site_check`: must **not** require `form_sent`; assert lead JS does not call the EU marker; reasonable checks for estimate wiring / apiBase shape.
5. Manuals updated in Russian (§4), including **DNS A** `api` → `193.228.139.99` and TLS verify; `manual_testing.md` § S3a checklist; architecture tree includes `scripts/mock_estimate/`.
6. `scripts/dev/check.sh` green. Progress: `READY_FOR_TEST (part B)`.

---

## 1. EU deploy artifacts (repo)

Create (missing on `master`):

| File | Intent |
|---|---|
| `Dockerfile` | Image for **chat** app (`uvicorn api.main:app --app-dir src … --no-access-log`, single worker). Respect existing `.dockerignore` (no `.env`, no traces). |
| `compose.yaml` | Services: `chat` (:8080), `mock` (run `python scripts/mock_estimate/server.py`, :8081), `caddy` (80/443) **or** document that host-level Caddy is used and compose only runs chat+mock. Prefer a compose that works both: (A) all-in-one for a clean VPS; (B) comments for “host Caddy already exists — run only chat+mock, import/snippet this site block”. |
| `Caddyfile` | Site block `api.agents-lab.ru` with path split; `encode`; TLS automatic; access log **without** client IP (e.g. omit `{remote}` / use Caddy log fields carefully per D-025). Comment block: “other demos: reverse_proxy localhost:8088” as placeholder — do not invent real demo hostnames. |

Notes for owner cutover (encode into `manuals/deploy.md`, not only comments):
- Public HTTP(S) goes through Caddy only.
- If something else currently owns `:80`, move it (example bind **8088**) before or while attaching this site block — **refine on host**; checklist item, not a rigid script.
- Agents never apply the live config; owner copies/merges Caddyfile snippet.

Optional: `scripts/deploy/eu_*.sh` only if it helps the owner; keep simple. Prefer documenting `docker compose up -d` in the manual.

Env on host: root `.env` with `APP_ENV=prod` + provider keys (names from `.env.example`). Compose must not bake secrets into the image.

---

## 2. Landing widget + lead form

**Files:** `ai_landing/js/config.js`, `widget.js`, `lead_form.js`; content texts in `content/site/widget.md` if needed; CSS only if estimate UX needs a class.

1. **apiBase:** Keep local default `http://127.0.0.1:8080` in the tracked file for dev. Ensure `scripts/deploy/build_sweb_bundle.sh --api-base https://api.agents-lab.ru` still rewrites bundle `config.js`. Document that prod upload **must** pass that flag (or equivalent). Do **not** hardcode secrets.
2. **Estimate button:** On click → `fetch(apiBase + "/estimate", { method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({mode:"mock", session_id: <optional from storage>}) })` → on 200 show `message` (textContent); if `cta.path` present, offer link to lead. On error/network → Russian friendly line + lead CTA. Do not charge chat limit (client-side only).
3. **lead_form.js:** Remove `markFormSent` EU fetch. After successful submit: `clearMiss()` / clear `ps_chat_miss_v1` only. Prefill from sessionStorage **unchanged**.
4. Soften any policy/widget copy that claims an EU `form_sent` marker (minimal honesty — not a full legal rewrite). Keep draft/noindex as-is.

---

## 3. site_check

**Files:** `dev/site_check/` (existing rules).

- Remove assertions that **require** `form_sent` in `lead_form.js`.
- Add assertion: `lead_form.js` must **not** contain `/form_sent` or `chat/miss` marker URL.
- Optional: widget references `/estimate` and `mode` mock (lightweight string checks).
- Keep secret/overclaim scans.

---

## 4. Manuals (Russian) — required

Per `documentation.mdc`:

### 4.1 `manuals/deploy.md` — replace EU stub with owner-operable section

Must include:
1. **DNS (owner):** create A-record name `api` for zone `agents-lab.ru` → IPv4 **`193.228.139.99`**. Wait for propagation. Agents do not create DNS.
2. **TLS:** Caddy obtains cert for `api.agents-lab.ru` once DNS points at the VPS; verify browser opens `https://api.agents-lab.ru/health` without warning.
3. **Compose / Caddy path split:** chat 8080, mock 8081; host Caddy may already exist — merge site block; move old :80 demos (example **8088**); checklist “confirm nothing else binds 80/443 unexpectedly”.
4. **Env:** `APP_ENV=prod`, keys from `.env.example`; never commit `.env`.
5. **RU site bundle:** rebuild with `--api-base https://api.agents-lab.ru` (and current `--noindex` policy until legal audit).
6. **Disable mock:** stop mock service; chat stays up; `/estimate` may 502.
7. **CORS note:** API allows both `https://www.agents-lab.ru` and `https://agents-lab.ru`.

### 4.2 Other manuals
- `manuals/architecture.md` — chat vs mock; no `form_sent`; tree + `scripts/mock_estimate/`; Caddy split.
- `manuals/configuration_guide.md` — prod CORS list both origins; `MOCK_ESTIMATE_PORT`; drop form_sent / miss_registry wording if obsolete.
- `manuals/quickstart.md` — local chat + mock ports; remove form_sent curl examples; estimate curl example.
- `manuals/manual_testing.md` — new **§ S3a** checklist (DNS/TLS, health, chat from www and apex if possible, estimate canned, no form_sent network call, T-S1-02 spot-check). Legal full audit **not** required here.
- `manuals/index.md` — tweak EU deploy blurb if it still says “S3 stub only”.

Do not invent new optional manuals.

---

## 5. Verify (part B)

```bash
source scripts/dev/env.sh
scripts/dev/check.sh
uv run --locked python -m dev.site_check
```

Append `agent_docs/progress/stage_3a.md`: `READY_FOR_TEST (part B)`.

---

## Out of scope (part B)

Applying live DNS/Caddy on the VPS (owner). Full legal clearance. Prune cron (S3). RU lead handler changes. New packages.
