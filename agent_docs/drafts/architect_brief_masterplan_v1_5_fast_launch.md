# Architect brief — masterplan v1.5 (MVP fast launch)

Status: DRAFT for @Architect · Owner-locked 2026-11-28  
Source dialog: `drafts/ticket_mvp_fast_launch.md` (ANSWERED) + owner chat 2026-11-25…28  
Do **not** implement code in this pass. Edit `plans/masterplan.md` (+ progress append). Optionally align `plans/system_design.md` overview so it does not contradict v1.5; leave detailed contracts to @Planner after ✅.

**Supersedes:** `drafts/masterplan_v1_5_delta.md` (S2a/S2b estimator split — obsolete for this repo’s MVP). Do not merge that delta into v1.5.

---

## 1. Intent (one paragraph)

Ship the marketing site + FAQ chat sooner. Real ТЗ→КП estimator is **out of this repo’s MVP** (spun out / separate project). Keep a **stable public HTTP surface** so the landing widget does not need rewiring when a real KP service appears. Chat stays in this repo as its own service; estimate/KP is a separate upstream behind the same public host paths.

---

## 2. Owner-locked decisions (do not reopen unless owner says so)

### Scope
| Id | Lock |
|---|---|
| L-01 | Full in-repo estimator (classify → effort → real КП, analogs, judge) is **out of MVP** until a later reopen. |
| L-02 | MVP instead: site (already on RU) + FAQ `/chat` + **mock estimate** behind a fixed path/contract. |
| L-03 | Modules `analogs` / `estimator` / `pricing` / `proposal` in this repo: **deferred / spun-out**; plans S2a / S2a_v2 / rewrite = historical or SUPERSEDED, not mainline. |
| L-04 | Old S2a `masterplan_v1_5_delta.md` is **replaced**, not merged. |

### Public URLs / routing
| Id | Lock |
|---|---|
| L-05 | RU site: `https://www.agents-lab.ru/` (lead form + static). |
| L-06 | EU API hostname: `api.agents-lab.ru` (DNS A → current EU VPS IP; owner configures DNS). No separate domain purchase. Temporary sslip/raw IP only if DNS lags — prefer subdomain. |
| L-07 | One public EU host; **path split in Caddy** (not one merged app): `/chat*` → this repo’s chat service; `/estimate*` → mock process now, real KP service later. Swapping estimate upstream must **not** touch chat. |
| L-08 | Mock may live as a thin script/process in this repo for now, but as a **separate port/upstream** from chat so it can be turned off without redeploying the FAQ bot. |

### Lead / PD / miss log
| Id | Lock |
|---|---|
| L-09 | Leads: only RU hosting (`lead_form` → Yandex Mail). EU never receives contacts (D-022 unchanged). |
| L-10 | Drop MVP use of `POST /chat/miss/{id}/form_sent`. Lead success statistics stay on RU. Prefill of redacted question on `/lead.html` via browser `sessionStorage` may remain; no EU callback after submit. |
| L-11 | Keep **redacted KB-miss question** log on EU (`data/traces/kb_miss/`, D-004): user may never open the lead form; miss text still informs FAQ edits. FAQ content updates remain manual (owner). |

### Chat access (temporary)
| Id | Lock |
|---|---|
| L-12 | Widget: **browser → EU `/chat` directly** (no RU reverse-proxy in MVP). |
| L-13 | Prod allowlist: CORS / `site_origin` = `https://www.agents-lab.ru` (exact origin string as used by the live site). |
| L-14 | Treat L-12/L-13 as a **temporary** posture; may change soon after launch (e.g. RU proxy + service token). Note as open risk, not a blocker. |
| L-15 | Future freelance-parser / Telegram → KP will need **non-browser auth** (service token or separate KP API). That is **not** solved by CORS; call out in decisions / S4 without designing the token scheme in v1.5 beyond “external KP + service auth later”. |

### Estimate mock contract (frame only; Planner fills fields)
| Id | Lock |
|---|---|
| L-16 | Path: `POST /estimate` on the EU public host (same host as chat, different upstream). |
| L-17 | `mock` is a **request mode/type** (e.g. field `mode: "mock"`), **not** an overloaded response `status` mixed with `pending` / `rejected`. When mock is requested (or is the only implemented mode), the estimate upstream returns a **canned** body immediately — no LLM, no SSE required in MVP. |
| L-18 | Real streaming / clarification / `pending` / `rejected` are **later additive** shapes; do not invent full S2b SSE in the masterplan stage exit for launch. Planner owns the exact JSON after Architect ✅. |

### Tickets / legal / git
| Id | Lock |
|---|---|
| L-19 | T-S1-02 (lead validation UX): treat as **likely done** — verify in launch HITL; not a masterplan scope fight. |
| L-20 | T-S1-03 (redaction → contact reminder): nice-to-have; not launch-blocking. |
| L-21 | T-S1-01 (`faq.html` from `content/`): design path now; site pages may stay hand-uploaded (FTP/SSH). KB/FAQ for the **bot** updates with `content/` (later: GitHub Actions → EU). Optional deterministic `dev/landing_build/` for `faq.html` when owner wants it. |
| L-22 | T-S1-04…06: post-launch / eval. |
| L-23 | Legal / D-029: keep **draft + noindex** until owner re-reads whole KB (not only policy). Launch stage may go live on tech/draft terms per owner; checklist stays in `drafts/legal_review.md`. |
| L-24 | Git: merge `fix/cr001-llm-api` into `master` before/with launch work. Keep `refactor/estimator-rewrite` unmerged; do not delete. |

### Process
| Id | Lock |
|---|---|
| L-25 | This brief does **not** edit `masterplan.md` itself — @Architect applies v1.5 after owner ✅ on the brief (or owner runs Architect). |
| L-26 | @Planner cuts the next stage **only after** masterplan v1.5 is APPROVED. Handoff stub: `drafts/planner_handoff_launch_stage.md`. |

---

## 3. Required edits to `plans/masterplan.md` (checklist)

Bump to **v1.5 · APPROVED (amended)** once owner ✅. Suggested changelog line:

> v1.5 — MVP fast launch: real in-repo estimator/КП deferred (external KP); mock `POST /estimate` behind Caddy path split; chat = this service; drop `form_sent`; public `api.agents-lab.ru`; temporary browser→EU CORS; S2 superseded / S3 exit without real КП; S4 → external KP.

### §1 Goal
- MVP no longer requires working in-repo estimator + real КП.
- MVP = landing + lead form (RU) + FAQ assistant (`/chat`) + mock estimate API (stable path) + deploy (RU site already; EU `api.`).
- Real КП / estimator = external service / later reopen; parser feeds **external KP**, not in-process estimator in this monolith.

### §2 Spec clarifications
- Update rows that assume Bitrix-era or “same backend estimates ТЗ” where needed.
- Add/clarify: public API host `api.agents-lab.ru`; chat vs estimate path split; mock mode; no `form_sent`.
- Keep D-022 / D-023 / D-029 substance; note temporary CORS-only browser access.

### §3 Stages
| Change | Guidance |
|---|---|
| S2 | Mark **deferred / SUPERSEDED for this repo MVP** (or replace row: “external KP / reopen”). Do not require S2a/S2b completion before launch. |
| New thin stage (name e.g. **S1.5** or **S3a** — Architect picks id) | Merge `fix/cr001-llm-api`; drop `form_sent`; mock estimate upstream + Caddy routes; widget/`apiBase` → `https://api.agents-lab.ru`; CORS `www`; deploy smoke. |
| S3 | Exit **without** E2E «настоящее КП». Enough: chat works on prod, mock estimate returns canned text, lead → email, draft legal still ok if owner accepts. |
| S4 | Parser ticket → calls **external KP** (service auth later), not `estimator` module inside this service. Amend/supersede D-019 accordingly. |

### §4 Modules
- `api`: `/chat`, `/health`; **no** lead routes; **no** required `form_sent`; estimate **not** implemented inside chat process (Caddy to mock/KP).
- `analogs` / `estimator` / `pricing` / `proposal`: status = deferred / out of MVP tree (code may still exist in git history/branches — do not treat as launch scope).
- `parser`: depends on external KP.

### §5 Libraries
- jinja2 / KP HTML: not required for mock launch.

### §6 Folders / rules
- Note optional mock estimate script location when Planner places it (e.g. under `scripts/` or small service dir) — Architect only flags that chat package must not own KP logic.
- Point rule-draft updates (pd-boundary: no `form_sent` exception path; tooling Caddy) to Planner/Architect drafts under `drafts/cursor_rules/` if needed — **do not** edit `.cursor/` from the agent.

### §7 Decisions log
Append (wording up to Architect), at least:

- **D-030 (suggested id — renumber if S2a used D-030… in drafts only):** MVP path split — chat service (this repo) vs estimate/KP (mock now, external later) on `api.agents-lab.ru` via Caddy; site uses stable paths.
- **D-031:** Drop `form_sent` from MVP; KB-miss redacted log remains (D-004); lead analytics on RU only.
- **D-032:** Temporary browser→EU chat with CORS = site origin; post-launch may add RU proxy / tighter auth; parser/KP uses service auth later.
- **Amend D-019:** parser no longer assumes in-process estimator in this monolith.
- **Call out** D-006, D-017, D-020, D-021: suspended for this repo’s MVP (apply in external KP project / future reopen). Do not delete history; mark superseded/deferred for MVP exit criteria.
- **Do not** apply the old S2a D-030…D-034 from `masterplan_v1_5_delta.md` as current MVP law.

### §8 Risks / open points
- Temporary CORS-only API abuse surface; revisit proxy/token after launch.
- DNS + TLS for `api.agents-lab.ru`; single worker; prune cron; other demos on same VPS to be retired over time.
- Legal draft/noindex until full KB read.
- Exact `/estimate` JSON → Planner.
- GH Actions for content→KB deploy → later; not blocking masterplan frame.

---

## 4. Explicit non-goals for this Architect pass

- No coder/tester instructions.
- No merge commits (owner/git later).
- No final OpenAPI for estimate (frame L-16…L-18 only).
- No RU chat proxy design beyond noting L-14.
- No deletion of `refactor/estimator-rewrite` branch.

---

## 5. Done when

1. `plans/masterplan.md` = v1.5 APPROVED (amended) reflecting locks above.  
2. Progress append: `MASTERPLAN_APPROVED v1.5`.  
3. Short note in progress or system_design that S2a delta draft is superseded.  
4. Owner ✅ → hand off to @Planner via `drafts/planner_handoff_launch_stage.md`.
