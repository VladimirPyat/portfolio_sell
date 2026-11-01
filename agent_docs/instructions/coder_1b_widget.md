# Coder instructions — Stage 1, part B: widget on all pages + lead-form hand-off

**Role:** @Coder · **Run order:** after `coder_1a_backend.md` (API must exist) → then @Tester `tester_1.md`
**Plan:** `agent_docs/plans/stage_1.md` (§4 pipeline, §5 items 8–10, §11)
**Contracts (binding):** `http_api.md` (`/chat`, `/chat/miss/{miss_id}/form_sent`, response + errors), `guard.md` (placeholders), `content.md`, `lead_form.md` (form contract unchanged)
**Rules:** `landing-site.mdc` (+ CSS split note `agent_docs/drafts/cursor_rules/notes/landing-site-css-split-S0.md`), `pd-boundary.mdc`, `paths-access.mdc`, `tooling.mdc`, `documentation.mdc`

**Run Mode:** default allowlist + sandbox. No installs, no network, no frameworks/CDN (vanilla JS, ES5-compatible style as in existing files).

**Hard rules**
- The widget never collects contacts; it sends only the redacted message + `session_id`.
- Never render model text as HTML: build DOM with `textContent`; anchors only for `[text](/path)` and `[text](https://…)` / `http://` (demo URL) patterns; `rel="noopener"` + `target="_blank"` only for external links; site links open in the same tab.
- No inline `style=`; every styled element has a class; CSS in existing sheets (`components.css` for the widget).
- Do not change `deploy/sweb/` handler code or `lead_form.md` behaviour. `lead.html` form fields stay as they are.

---

## Acceptance criteria

1. Widget present and working on **every** page: `index`, `about`, `faq`, `policy`, `consent`, `lead`, `thanks`, `cases/index`, `cases/order-scout`, `cases/site-assistant`.
2. Chat round-trip against the local API: session id persisted in sessionStorage, replies rendered safely with links, `chat_left` shown discreetly, error codes mapped to Russian texts.
3. `action: "feedback_form"` → button «Отправить вопрос владельцу» → same-tab `/lead.html`, `message` prefilled with the redacted question (editable); after a successful lead submit `lead_form.js` calls `form_sent` once and clears the pending miss.
4. `action: "estimator"` → «Оценить ТЗ» button highlighted + short hint; the button itself is client-side only (stub text, no backend call, no limit charge).
5. `limit_chat` / `provider_unavailable` / `internal` / `invalid` → lead-form CTA + contacts.
6. API base configurable (`js/config.js`); bundle script can set it for prod.
6a. D-029 disclosure in place: widget pre-send note with `/policy.html` link; policy «Чат-помощник» section (30 d, ~2 h, IP not stored, masking limits); privacy FAQ answers without overclaim.
7. `site_check` extended and green; `scripts/dev/check.sh` green.

---

## 1. API base — `ai_landing/js/config.js` (new)

```js
window.AgentsLabConfig = { apiBase: "http://127.0.0.1:8080", maxMessageChars: 1000 };
```
No secrets. `maxMessageChars` hand-synced with `config/app.yaml` `chat.max_message_chars` (comment says so). Loaded before `pd_redact.js` and `widget.js` on every page.

`scripts/deploy/build_sweb_bundle.sh`: new flag `--api-base URL` → overwrite `public_html/js/config.js` in the bundle with that `apiBase` (validate `https://` unless `--noindex` dev bundle; print the value). Default: keep the repo file. Update the usage line.

## 2. Widget markup → built by JS

- `ai_landing/js/widget.js` builds the widget DOM itself (container `div.widget#site-widget` appended to `body` if absent) so pages only include scripts. Remove the static widget markup from `index.html` (keep classes/ids identical so CSS still applies).
- Parts: header (title «Помощник по сайту и разработке», subtitle), PD warning (text from `content/site/widget.md`), messages list, redaction notice, form (input `maxlength = maxMessageChars`, class `widget__input ym-disable-keys` for Metrica masking), action row: «Оценить ТЗ» (`button.widget__estimate`), «Оставить заявку» → `/lead.html`, Telegram, Email (from `content/site/contacts.md`).
- Every page includes, before `</body>` (paths relative per depth — `js/…` or `../js/…`): `config.js`, `pd_redact.js`, `widget.js`. `lead.html` keeps `lead_form.js` too.

## 3. Chat logic — `widget.js`

- Storage keys: `ps_chat_session_v1` (session id), `ps_widget_history_v1` (display history of **redacted** turns, last 40 — existing), `ps_chat_miss_v1` (pending miss `{miss_id, session_id, question}`).
- Send: trim → `PdRedact.redactText` → show redaction notice when changed → `fetch(apiBase + "/chat", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({message, session_id})})` → disable input while waiting, show a typing indicator.
- On 200: store `session_id`; append reply (safe link rendering); handle `action`:
  - `feedback_form` → inline button «Отправить вопрос владельцу» under the reply; click → save `ps_chat_miss_v1` = `{miss_id, session_id, question: <redacted user text>}` → `location.href = "/lead.html"` (same tab — sessionStorage must survive).
  - `estimator` → add CSS modifier `widget__estimate--highlight` + one-line hint «Опишите задачу через кнопку „Оценить ТЗ“».
- On error JSON `{error}`: `empty` / `too_long` → inline hint (limit value); `limit_chat` → message «Лимит сообщений на сегодня исчерпан» + lead CTA; `provider_unavailable` / `internal` / `invalid` / network failure → «Сейчас не получается ответить» + lead CTA + contacts.
- «Оценить ТЗ» click → append a bot message with the neutral stub text from `content/site/widget.md` § «Оценить ТЗ»; no fetch.
- Error texts and stub text: copy from `content/site/widget.md` (hand-sync; comment in JS names the source).

## 4. Lead form hand-off — `ai_landing/js/lead_form.js`

- On load: if `ps_chat_miss_v1` exists and `#lead-message` is empty → set its value to `question` (trimmed to its `maxlength`); the user can edit. Show a small note «Вопрос из чата подставлен — можно отредактировать» (class-based).
- After the JSON response `{ok: true}`: if a pending miss exists → `fetch(apiBase + "/chat/miss/" + encodeURIComponent(miss_id) + "/form_sent", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({session_id})})`, ignore any failure, then remove `ps_chat_miss_v1`. **Never** send form values to the EU API.
- No-JS path unchanged (no prefill, no marker — accepted).

## 5. Content

**Disclosure (masterplan D-029, rule draft `pd-boundary.mdc` item 9)** — plain words, no overclaim (never «ПД гарантированно не попадают в модель»):
- Widget pre-send note (above the input, always visible): text is masked automatically (phones, emails, Telegram), names and addresses may not be — please do not enter personal data; contacts only via «Оставить заявку»; link «Как мы обрабатываем данные» → `/policy.html`. Source text in `content/site/widget.md` § «Предупреждение».
- `content/site/policy_placeholder.md` + `ai_landing/policy.html`: new section «Чат-помощник» — chat text is masked in the browser and on the server, then processed on our server in the EU and by language-model providers (may be outside Russia; names → `TODO(owner)`); dialog history is kept in memory for about 2 hours; redacted text of unanswered questions is kept up to 30 days to improve the FAQ, then deleted; IP is not stored (only a daily hash in memory for limits); masking does not catch names / addresses; contacts go only through the lead form (RU hosting → Yandex Mail). Mark `<!-- HITL: owner + legal review (D-029) -->`.
- Privacy FAQ answers: in `content/faq/data_privacy.md` (`data_privacy-chat`) and `content/faq/objections/data_privacy.md` (`obj-data-chat-logs`) replace **only** the overclaiming sentences («поэтому персональные данные не передаются в языковую модель», «…и в языковую модель не передаются») with the D-029 wording (masked automatically; names / addresses may not be caught; please do not enter PD). Do not touch other entries (owner review in progress).

- `content/site/widget.md`: add sections «Тексты ошибок чата» (empty, too_long, limit_chat, unavailable) and «Оценить ТЗ» (neutral stub, e.g. «Оценка ТЗ появится здесь. Пока опишите задачу в форме заявки — мы ответим лично.» — owner may rewrite; no «функция в разработке»). Mark `<!-- HITL: owner reviews -->`.

## 6. site_check — `dev/site_check/`

Add rules: every HTML page includes `config.js`, `pd_redact.js`, `widget.js` (correct relative path); `widget.js` contains a `/policy.html` link (D-029 note); `policy.html` contains the «Чат-помощник» section heading; no page / content file contains the overclaim phrases «не передаются в языковую модель» / «гарантированно не попадают»; `config.js` has no key-like strings and `apiBase` is an `http(s)://` URL; `widget.js` uses `textContent` for messages and contains no `innerHTML =` assignment with reply data (simple grep: forbid `innerHTML`); widget input has `ym-disable-keys` (check in JS source); `lead_form.js` references `form_sent` and does not reference `phone`/`email` field values in the `form_sent` request (grep for the body building `session_id` only — keep the check simple and documented). Existing rules unchanged.

## 7. Docs (Russian)

- `manuals/quickstart.md` — «Чат локально»: start `scripts/dev/run.sh` (API :8080) and the lead dev server (:5500, serves `ai_landing/`), open any page, chat; how to check the prefilled form + marker in `data/traces/kb_miss/`.
- `manuals/deploy.md` — bundle flag `--api-base https://api.<domain>` (S3; until then the site is offline after the probe).
- `manuals/architecture.md` — widget section: all pages, JS-built markup, storage keys, hand-off to `lead.html`.

## 8. Handoff

Gate: `source scripts/dev/env.sh && scripts/dev/check.sh` green; `uv run --locked python -m dev.site_check` green. Manual local smoke (no real LLM needed: run the API with a fake LLM factory or just verify error paths with the API stopped): widget on several pages, error mapping, prefill on `lead.html`, `form_sent` call visible in the API access log. Append `READY_FOR_TEST (part B)` + summary to `agent_docs/progress/stage_1.md`. Blockers → `agent_docs/reports/BLOCKED.md`.
