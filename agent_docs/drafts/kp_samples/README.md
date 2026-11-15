# Sample КП — учебные пары «ТЗ + КП»

Status: DRAFT 2026-11-14. For template + agent slot discussion. Not contracts. Prices are seeds.

| Folder | Mode | Point of the sample |
|---|---|---|
| `a_cosmetics_consultant/` | standard | only real risk = medicine-adjacent phrasing; no invented PD/accuracy/future scope |
| `b_metal_sketch/` | standard + §0 | fragment→expand; risks only broad scope + sketch error; no fluff in §3 |
| `c_faces_archive/` | **сложные условия** | prefer path **without new biometrics**; A/B/C variants; orient-only numbers |

Each folder: `tz.md` (source) + `kp.json` (schema) + `kp_rendered.txt` (template only) + `kp.md` (earlier prose draft, superseded by JSON path).

**Canonical path:** fill `kp.json` by rules in `kp_json_rules.md` → `python render_kp_text.py kp.json` → text. No LLM on render.

Contacts: from `content/site/contacts.md` (Agents Lab).

---

## Agreed КП outline (owner 2026-11-14)

0. Title: «КП на разработку \<…\>» + brand / year / contacts (header and/or footer).  
1. Input & output **as stated in the TZ**.  
1.1 Gaps → **our proposals** (table), not silent invention.  
2. Stack.  
3. Large stages only (MVP → test demo → full handover); **total term + cost**; **no per-module hours** in the КП; schedule with humans.  
4. Risks: closed **catalog of possible kinds**, but emit a row **only if probability is real from the TZ / profile** (evidence or strong signal). Do **not** invent PD / accuracy / «what if they later ask for X». Mitigations + «нужна консультация с человеком» only when that risk actually fires.  
5.1 Questions that move architecture / load / cost / terms.  
5.2 Source materials — to start work, little effect on the number.  
6. Offer disclaimer + Agents Lab. No filler sentences («часы не расписываем» etc.) in the client text.

Deviations: do not rewrite the client’s goal; constructive order (fragment → expand). Prefer weaker-risk variants when the TZ does not force the heavy one (e.g. no new biometrics).

---

## Slots ↔ who fills them (pipeline)

LLM steps = facts / wording only. Hours, rates, stage sums, risk **selection from catalog**, KP mode, stack options from rules → **code**. Existing `llm` module; additive tasks only.

| # | Slot / block in КП | Produced by | Notes |
|---|---|---|---|
| — | `kp_mode`: `standard` \| `complex_conditions` | **code** | from hard nodes, sensitive domain, `rule_draft` / `free` / `custom_unit`, unproven stack |
| — | `title` («КП на разработку …») | **code** + short phrase from type/tags (optional tiny LLM polish) | |
| — | `brand_header` / `footer` (Agents Lab, year, contacts) | **code** from `content/site/contacts.md` | |
| 1 | `io_from_tz` — вход/выход как в ТЗ | **LLM** (classify / understanding) | multi-line OK; no ₽/hours |
| 1.1 | `proposals[]` — где ТЗ дырявое | **LLM** proposes + **code** filters by type defaults | table |
| 0 / B | `work_order` — порядок гипотез / расширение | **code** templates when flags: broad scope, many sources, high accuracy, `simpler_possible` | multi-line |
| 2 | `stack_rows[]` | **code** (`stack_catalog` / unit stack rules) after modifiers | LLM never invents libraries |
| 3 | `stages[]` labels only (MVP / показ / передача) | **code** | |
| 3 | `total_term_ru`, `total_price_ru` | **code** (scoring); optional bands | **no hour table in КП** |
| 3 | `optional_after_mvp` (ext. check / pilot) | **code** | one-liners |
| 3 | `runtime_costs_note` | **code** | |
| 4 | `risks[]` | LLM (or rules) scores **probability / applicability** per catalog key from TZ evidence; **code** drops keys below threshold; snippets only for kept keys | empty §4 allowed if nothing real |
| 4 | `human_consult_banner` / consult phrase | **code** when kept risks / hard nodes require it | fixed wording; not a dumping ground for hypotheticals |
| 5.1 | `arch_questions[]` | **code** sensitivity (data size, PD, load, channel, …); LLM may phrase | cap 5–6 interactive |
| 5.2 | `materials_checklist[]` | **code** by type template | examples of docs/results — not priced |
| 6 | `disclaimer` | **code** by `kp_mode` | |
| — | Internal only: unit hours, R1–R4 lines, risk reserve % | **code** | never in client КП (this revision) |

### Agent / step map (full set; implement in two code phases)

```text
Phase 1 (basic)
  guard → classify/facts (LLM) → profile rules + gate (code)
       → modules/tags (LLM) → composer units + stack + score (code)
       → empty answers = defaults → open_questions (code)
       → render КП from slots (template; multi-line fields OK)
       → research stub: custom_unit + complex mode / consult phrase

Phase 2
  + clarification loop (≤5–6 arch questions; re-run)
  + research agent (search → rule_draft → +30% / complex mode)
  + richer writer only if template slots still need prose polish
```

| Step | LLM? | Feeds slots |
|---|---|---|
| Classification / facts | yes | io hints, type, tags, risk **signals** |
| Clarifications (phase 2) | dialog + tools; question **list from code** | fills 5.1 answers → re-compose |
| Modules (+ complexity class hints) | yes (keys / scale, not hours) | composer input |
| Per-unit hours & price | **no — code** | total term/price only in КП |
| Research (phase 2) | yes + search | may set `rule_draft` → complex mode |
| Template render | no | all client text assembled |

---

## Risk catalog (seed; emit only if applicable)

Catalog = checklist for the agent, **not** a list to paste into every КП.

| key | Emit when (need evidence / high probability) | Do **not** emit when |
|---|---|---|
| `health_medicine` | TZ bans diagnoses / health advice, or domain is clearly medical-adjacent (e.g. «средство от сухости кожи») | просто каталог товаров без мед. формулировок |
| `pd_*` / `biometrics` | TZ asks to collect/store contacts, faces, HR identity, sensitive fields | обычный чат без сбора ПД (optional light mask — ops note, not a «риск» row) |
| `accuracy_critical` | TZ states critical % / money / HR sanctions / safety | «подбор по правилам каталога» without accuracy SLA |
| `high_complexity_unproven` | no matching rule, custom train, or client insists on unproven stack **now** | hypothetical «а вдруг потом попросят» |
| `broad_scope` | TZ literally asks for unbounded scope in one go | normal MVP-sized TZ |
| `input_quality` | TZ input is noisy sketches/photos/scans that drive money | clean structured forms only |
| `high_load` | TZ states high volume / many cameras / many lines | silent on load |

Rule for coder/planner: `risks[]` length 0..N; cosmetics sample → typically **one** row (`health_medicine`).

---

## Next

1. Owner edits wording in `a|b|c/.../kp.md` if needed.  
2. Planner: contracts + `types.yaml` / `units.yaml` / risk catalog + KP Jinja slots from this README; instructions with Phase 1 / Phase 2 code split; full product scope (clarifications + research) in the plan.  
3. Optional: fourth sample (voice call-center) if banner+voice risks need another shape.
