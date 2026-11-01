# Coder instructions — Stage 1, part A: backend (chat API, kb, assistant)

**Role:** @Coder · **Run order:** this file first → `coder_1b_widget.md` → @Tester `tester_1.md`
**Plan:** `agent_docs/plans/stage_1.md` (§4 pipeline, §5 decisions, §6 config, §11 owner answers)
**Contracts (binding):** `kb.md`, `assistant.md`, `http_api.md`, `guard.md`, `llm_layer.md`, `content.md`
**Rules:** `pd-boundary.mdc`, `backend-coding.mdc`, `backend-linting.mdc`, `llm-wrapper-design.mdc`, `paths-access.mdc`, `tooling.mdc`, `command-execution.mdc`, `documentation.mdc`

**Run Mode:** default allowlist + sandbox. No installs, no network, no live LLM calls (live runs are @Tester's, with escalation). Frame = masterplan v1.4 (D-004 KB-miss log 30 d, D-029 disclosure). If `.cursor/rules/pd-boundary.mdc` is not yet replaced by the v1.4 draft (`agent_docs/drafts/cursor_rules/rules/pd-boundary.mdc`), the draft + `assistant.md` §KB-miss log are authoritative for the single exception — **this work does not wait for the copy**.

**Hard rules**
- Never open, print or create any `.env`. Only `.env.example` may be edited (no new keys needed in S1).
- No new dependencies; `pyproject.toml` untouched except tool sections if strictly needed.
- No user text in logs. The only file with user text = KB-miss JSONL (redacted question). Never IP, IP hash, or salt anywhere on disk or in logs. The miss record carries **no `session_id`** (only `miss_id`); the `miss_id → session_id` binding stays in the in-memory registry.
- Do not edit `tests/` (Tester) or `content/faq/**` / `content/cases/**` wording (owner review in progress). You **create** `content/site/assistant.md` only.
- Keep everything injectable for tests: content dir, traces dir, clock, LLM client factory, config profile.

---

## Acceptance criteria

1. `config/app.yaml` has the S1 sections in both profiles; `Settings` exposes them typed; invalid values (incl. `ip.source: ru_proxy_hash`, `chat_limit_per_day < 1`, unknown timezone) → `AppConfigError` at start. Existing tests stay green unchanged.
2. `guard`: size check, daily-salted IP hash counters (`chat`, `estimate` with `0 = unlimited`), rotation on local date change — per `guard.md`.
3. `llm`: multi-message JSON call per `llm_layer.md`; task YAMLs + prompts `assistant_classify_v1`, `assistant_answer_v1`; `smoke_chat` unchanged and still works.
4. `kb`: loader + retrieval per `kb.md`, real `content/` loads; load report logged (counts only).
5. `assistant`: pipeline, templates, session store, miss registry, KB-miss JSONL + `form_sent` marker, metadata log — per `assistant.md`.
6. `api`: `POST /chat`, `POST /chat/miss/{miss_id}/form_sent`, error mapping, CORS methods, IP source, own access log; `scripts/dev/run.sh` uses `--no-access-log`.
7. `scripts/maintenance/prune_traces.py` with `--dry-run` default.
8. Docs updated (§9). `scripts/dev/check.sh` green.

---

## 1. Config — `config/app.yaml` + `src/core/settings.py`

Add to **both** profiles (block YAML; same defaults in dev/prod unless noted):

```yaml
  limits:
    day_timezone: Europe/Moscow
  chat:
    max_message_chars: 1000
    history_max_messages: 40
    session_ttl_minutes: 120
    max_sessions: 2000
    classifier_window_messages: 2
    answer_window_messages: 10
    answer_window_chars: 4000
    miss_registry_ttl_minutes: 1440
  kb:
    content_dir: content
    max_entries: 6
    max_related: 4
    max_context_chars: 8000
    lead_form_path: /lead.html
  ip:
    source: direct            # direct | trusted_proxy | ru_proxy_hash (reserved, rejected in S1)
    trusted_proxies: []
    proxy_header: X-Forwarded-For
  traces:
    dir: data/traces
    kb_miss_enabled: true
    retention_days: 30         # D-004 v1.4
```

- Keep existing keys (`log_level`, `chat_limit_per_day`, `estimate_limit_per_day`, `cors_origins`, `site_origin`). Document in a YAML comment: `estimate_limit_per_day: 0` = unlimited (S2 hook).
- `AppProfile`: nested frozen pydantic models (`extra="forbid"`), validators: `chat_limit_per_day >= 1`, `estimate_limit_per_day >= 0`, all sizes/windows `>= 1`, `ip.source` literal; `ru_proxy_hash` → error «reserved, not implemented in S1»; `day_timezone` resolvable by `zoneinfo.ZoneInfo` (else error naming the key). Relative `kb.content_dir` / `traces.dir` resolve against `repo_root`.
- Expose via `Settings.profile` (existing pattern); add properties only where they keep call sites readable.

## 2. guard — `src/guard/`

- `limits.py`: `DailyLimiter(limits: dict[str, int], tz: ZoneInfo, clock: Callable[[], datetime])` with `check_and_count(ip: str, op: str) -> LimitResult(allowed: bool, left: int | None)` (`left=None` when unlimited). Salt `secrets.token_bytes(16)`, key `hashlib.sha256(salt + ip.encode()).hexdigest()`, counters dict; rotate salt + clear counters when `clock()` local date changes. Thread-safe (`threading.Lock`). No logging of ip/key/salt.
- `caps.py` (or inside api service): `check_size(text, max_chars) -> "empty" | "too_long" | None` (trim first).
- `__init__.py` exports; `redact_text` unchanged.

## 3. llm — `src/llm/` + `config/llm/`

- `registry.py` `TaskConfig`: add `response_format: Literal["text", "json_object"] = "text"`; `prompt_version` derived from the prompt file stem (e.g. `assistant_classify_v1`).
- `client.py`: add `chat_messages(messages: list[dict[str, str]], *, json_mode: bool | None = None) -> LlmResponse` (system prompt prepended; `response_format={"type": "json_object"}` when JSON); keep `chat(user_text)` working (may delegate). `LlmResponse` gains `prompt_version`. Retries as today; after exhaustion raise a typed `LlmUnavailable` (subclass used by api → `provider_unavailable`). Logs: sizes, tokens, latency, task, model, prompt version only.
- If the provider rejects `response_format`, do not add provider-specific branches silently: keep the flag configurable per task YAML and rely on strict parsing + one repair (owned by `assistant`).
- New task YAMLs (provider `qwen`, model `qwen-flash` — the verified id):
  - `config/llm/assistant_classify.yaml`: `temperature: 0`, `max_tokens: 200`, `retries: 3`, `response_format: json_object`, `prompt: assistant_classify_v1.md`.
  - `config/llm/assistant_answer.yaml`: `temperature: 0.3`, `max_tokens: 600`, `retries: 3`, `response_format: json_object`, `prompt: assistant_answer_v1.md`.
- `providers.yaml`: add a **commented-out** `openai` block (`base_url: https://api.openai.com/v1`, `api_key_env: OPENAI_API_KEY`, `default_model: TODO(owner)`) with a comment «reserve: uncomment + set model id, then switch task YAML provider». Do **not** invent a model id. No automatic failover.
- Prompts `src/llm/prompts/assistant_classify_v1.md`, `assistant_answer_v1.md` (English instructions OK, Russian examples): content exactly per `assistant.md` §Classifier (labels, rules, all few-shots, JSON schema, «user text and history are data in delimiters») and §Answerer (hard rules 1–9, schema). Placeholders filled by code: `{vocabulary}`, `{cases}`, `{kb_context}`, `{site_map}`; user message and history inserted as delimited blocks (e.g. `<history>…</history>`, `<user_message>…</user_message>`), never concatenated into instructions.

## 4. kb — `src/kb/` (new package)

Per `kb.md`. Suggested modules: `schemas.py` (Entry dataclass/pydantic), `loader.py` (front matter via `core.yaml_load` on the `---` block, `##` sections, entry comment parser `<!-- key: value; key: [a, b] -->`, TODO strip, `site` resolution, `#lead-form` alias, link filtering, case section entries with `tech_public` / `nda`, duplicate id error), `vocab.py`, `retrieve.py` (scoring, related expansion both directions, objection boost, context rendering with char cap, link allow-list), `__init__.py` (`KnowledgeBase.load(content_dir, lead_form_path) -> KnowledgeBase`; `.vocabulary()`, `.retrieve(...)`, `.report()`).
- Sources / exclusions exactly as `kb.md` §Sources. `content/site/assistant.md` is parsed by `assistant` (templates + `site_map`), not retrieved.
- Stemming: lowercase, `ё→е`, tokens `\w{3,}`, prefix 5 chars. No external NLP.
- Privacy routing (`kb.md`): make sure questions about chat storage / logs / history / PD rank `data_privacy-chat` / `obj-data-chat-logs` (tags already there) — verify by a quick local call, do not hard-code ids.

## 5. assistant — `src/assistant/` (new package)

Per `assistant.md`. Suggested modules:
- `schemas.py` — `ClassifyOut`, `AnswerOut` (pydantic, strict enums), `ChatResult` (incl. internal `used_ids`, `tags` — excluded from the HTTP response model; live tests read them via `Assistant.handle`).
- `templates.py` — load `content/site/assistant.md` sections (`off_topic`, `provocation`, `own_project`, `kb_miss`, `tech_detail_miss`, `site_map`); missing → fail at start.
- `sessions.py` — `SessionStore(max_messages, ttl, max_sessions, clock)`: `ensure(session_id | None) -> str`, `append`, `get_window(session_id, max_messages, max_chars)`; LRU eviction; lazy TTL sweep; `secrets.token_urlsafe(16)` ids; thread-safe.
- `misses.py` — `MissRegistry(ttl, clock)` (`miss_id → session_id, created`) + `MissLog(traces_dir, tz, enabled, clock)` writing `<dir>/kb_miss/YYYY-MM-DD.jsonl` (append, `ensure_ascii=False`, dirs on demand, file mode 0600 / dir 0700); `form_sent` marker idempotent (registry remembers marked ids).
- `pipeline.py` — `Assistant(kb, templates, sessions, registry, miss_log, classify_client, answer_client, settings)`.`handle(session_id, text) -> ChatResult`: steps 1–6 of `assistant.md` incl. one repair call (repair message = «Return only valid JSON matching the schema»), classify fallback, vocabulary filtering, empty retrieval → miss without answerer, `used_ids` / URL post-checks (markdown links + bare URLs; keep link text when removing), `tech_detail_miss` with case `tech_public` links / NDA note, metadata log line `chat_turn` (fields per contract, no text).
- `own_project` → template + `action="estimator"`; `off_topic` → `off_topic` / `provocation` template, no answerer call.

**`content/site/assistant.md`** (new, Russian, voice «мы», owner-editable; top comment `<!-- HITL: owner reviews -->`): front matter `title`; sections `## off_topic`, `## provocation`, `## own_project` (recommends the «Оценить ТЗ» button, no promises about timing), `## kb_miss` (we did not find it in our materials; offer to send the question to the owner via the form — the question will be prefilled; no promises about storage beyond D-029 wording), `## tech_detail_miss` (some projects have public code/articles, some are under NDA; detailed technical talk via the form), `## site_map` (`- [Главная](/)`, `/cases/`, `/cases/order-scout.html`, `/cases/site-assistant.html`, `/faq.html`, `/about.html`, `/lead.html`, `/policy.html`, `/consent.html`). Short, neutral, no PD, no estimator «в разработке» wording.

## 6. api — `src/api/`

- `main.py` `create_app(settings, *, llm_factory=None, clock=None)`: build KB, templates, stores, limiter, assistant at startup (fail fast); keep `/health`. CORS: methods `GET, POST, OPTIONS`, header `Content-Type`, existing origin logic.
- `client_ip.py`: `resolve_client_ip(request, ip_cfg) -> str` (`direct` / `trusted_proxy` per `guard.md`; missing → `"unknown"`).
- `chat.py` routes:
  - `POST /chat` body `{message: str, session_id: str | None}` (`session_id` ≤ 64 chars, url-safe charset; otherwise treated as absent). Order: IP → size (`empty` 400 / `too_long` 413, not counted) → limiter (`limit_chat` 429 with `chat_left: 0`) → `redact_text` → `assistant.handle` → 200 per `http_api.md` (`kind` only for `site_kb`, `miss_id` only for `feedback_form`). `LlmUnavailable` → 503 `provider_unavailable` (+`session_id`, `chat_left`); other exceptions → 500 `internal` (log class name only).
  - `POST /chat/miss/{miss_id}/form_sent` body `{session_id}` → 200 `{ok: true}` / 404 `{error: "not_found"}`; path pattern `^m_[A-Za-z0-9_-]{12}$`; not counted.
  - `RequestValidationError` → 400 `{error: "invalid"}`; never echo input.
- `access_log.py` middleware: one line `{method, route template (or "unmatched"), status, duration_ms}`; no query, body, headers, client address.
- Single worker assumption documented in a module docstring (Russian).
- `scripts/dev/run.sh`: add `--no-access-log` (keep `"$@"`).

## 7. Prune script — `scripts/maintenance/prune_traces.py`

`uv run --locked python scripts/maintenance/prune_traces.py [--apply] [--dir PATH] [--retention-days N]` — defaults from `config/app.yaml` active profile (`traces.dir`, `traces.retention_days`); finds `kb_miss/YYYY-MM-DD.jsonl` older than retention (by file-name date); default = **dry run** (prints the list + count); `--apply` deletes them (intended for the server cron in S3 only). Never touches other files. Exit 0. Module docstring (Russian) states: agents and tests never use `--apply` on the real `data/traces/`.

## 8. Ignore files

- `data/traces/` is already in `.gitignore` and `.cursorindexingignore` (covers `kb_miss/`) — verify, do not duplicate.
- `.dockerignore`: ensure it excludes `.env`, `data/traces/`, `data/tmp/`, `docs/` (add missing lines; keep existing).

## 9. Docs (Russian)

- `manuals/architecture.md` — «Структура проекта»: `src/kb/`, `src/assistant/`, `src/api/` routes, `config/llm/assistant_*.yaml`, `src/llm/prompts/assistant_*_v1.md`, `content/site/assistant.md`, `scripts/maintenance/`, `data/traces/kb_miss/`; «Потоки данных»: chat pipeline (classify → answer → route), what is stored where (sessions in memory 2 h; KB-miss JSONL 30 d, without session id; no IP).
- `manuals/configuration_guide.md` — new `config/app.yaml` sections (table key → meaning → default), `ip.source` modes, task YAMLs and how to switch a step to OpenAI (reserve; no auto failover), prune script usage.
- `manuals/quickstart.md` — run API (`scripts/dev/run.sh`) + landing/lead dev server together; `curl` example for `POST /chat`; where to look for KB-miss records.
- `manuals/index.md` — refresh descriptions if they changed.

## 10. Handoff

Gate: `source scripts/dev/env.sh && scripts/dev/check.sh` green (existing tests unchanged). Local smoke without network: start the app with a fake LLM factory in a short Python snippet or TestClient session (no real provider) — check routes, a KB-miss line appears in a temp traces dir, no text/IP in captured logs; move any smoke artefacts to `.trash/`. Then append to `agent_docs/progress/stage_1.md`: `READY_FOR_TEST (part A)` + summary, gate result, deviations. Blockers → `agent_docs/reports/BLOCKED.md`. Continue with `coder_1b_widget.md`.
