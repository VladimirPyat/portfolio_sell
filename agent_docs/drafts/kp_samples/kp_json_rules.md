# КП JSON — rules (deterministic render)

Status: DRAFT 2026-11-15. Owner direction: agent fills a **fixed JSON schema**; final КП text is assembled **only by template** (no LLM on the last step). No internal reasoning in client-facing fields.

Samples: `*/kp.json` → `python render_kp_text.py <kp.json>` → plain text.

---

## Principles

1. **JSON is the only variable content.** Section titles, disclaimers, brand lines, table headers come from the template / fixed copy.
2. **No рассуждения in the КП.** Do not explain why we thought something, what we rejected «на всякий случай», or how the band compares to freelance. Only: facts from TZ, short proposals, stack rows, totals, applicable risks, questions, materials.
3. **Tight fields for TZ / stack / terms.** Phrases are short inventory lines (inputs, outputs, stack cells). Freedom ≈ 0 except:
   - `proposals[]` / `variants[]` when the TZ is ambiguous;
   - `extra_checks` (optional): 1–2 short lines only if mode is complex or research/hypothesis checks were added.
4. **Risks & questions:** more prose allowed, but **≤ 2–3 sentences per text field** (`evidence`, `action`, each question).
5. **Emit risks only if probable** from TZ/profile (see README risk catalog). Empty `risks` → template omits §4 or prints a single fixed line «Существенных рисков по формулировке ТЗ не выявлено.» — owner choice; default = **omit section**.
6. **Assembly is code.** Scoring writes `term_ru` / `price_ru`; stack catalog writes `stack[]`; risk filter writes `risks[]`. Renderer never calls the LLM.

---

## Schema (`KpDocument`)

```json
{
  "schema_version": 1,
  "mode": "standard | complex_conditions",
  "title_subject": "string — what we develop (after «КП на разработку»)",
  "inputs": ["string", "..."],
  "outputs": ["string", "..."],
  "proposals": [{"topic": "string", "proposal": "string"}],
  "variants": [{"id": "A", "summary": "string", "note": "string", "preferred": true}],
  "work_order": ["string — short step", "..."],
  "extra_checks": ["string — only complex/research", "..."],
  "stack": [{"layer": "string", "choice": "string", "choice_alt": null}],
  "stages": [
    {"key": "mvp", "deliverable": "string"},
    {"key": "demo", "deliverable": "string"},
    {"key": "handover", "deliverable": "string"}
  ],
  "term_ru": "string — e.g. около 3–4 недель",
  "price_ru": "string — e.g. порядка 85–90 тыс. ₽",
  "price_is_orient_only": false,
  "optional_after_mvp": ["string", "..."],
  "runtime_excluded": ["string", "..."],
  "risks": [
    {
      "key": "health_medicine",
      "title": "string",
      "evidence": "string ≤ 2–3 sent. — from TZ",
      "action": "string ≤ 2–3 sent. — what we do"
    }
  ],
  "arch_questions": ["string", "..."],
  "materials": ["string", "..."],
  "contacts": {
    "brand": "Agents Lab",
    "year": 2026,
    "email": "vpyatnitsky@yandex.ru",
    "telegram": "https://t.me/v_pyatnitsky",
    "telegram_label": "@v_pyatnitsky"
  }
}
```

### Field rules

| Field | Required | Source | Notes |
|---|---|---|---|
| `mode` | yes | code from hard nodes / sensitive / rule_draft | drives banner + disclaimer variant |
| `title_subject` | yes | code + type/tags (optional short LLM noun phrase) | template: `КП на разработку {title_subject}` |
| `inputs` / `outputs` | yes | LLM extract from TZ, validated | bullets; no commentary |
| `proposals` | if gaps | LLM + type defaults | omit subsection if empty |
| `variants` | if several architectures | LLM/code | omit if empty; preferred flagged |
| `work_order` | if fragment→expand or staged hypothesis | code templates + short fills | omit if empty; **no essays** |
| `extra_checks` | rare | research / complex only | omit if empty |
| `stack` | yes | code stack rules | `choice_alt` optional second column |
| `stages` | yes | code; keys fixed | deliverable one line |
| `term_ru` / `price_ru` | yes | scoring | preformatted; not raw hours |
| `price_is_orient_only` | yes | true iff complex_conditions | template adds «не фикс» |
| `optional_after_mvp` | no | code | |
| `runtime_excluded` | no | code | tokens, hosting, GPU… |
| `risks` | no | catalog filter by probability | empty → omit §4 |
| `arch_questions` | no | code sensitivity | |
| `materials` | no | type template | |
| `contacts` | yes | site content / config | |

### Forbidden in any string field

- Hours per module, R1–R4 tables, internal flags, freelance ratios
- «мы подумали / не стали включать / на всякий случай»
- Digits inventing new prices not equal to `price_ru`
- Meta about the agent («оценка агента» only in **fixed** complex banner/disclaimer copy, not free text)

### Length caps (validator)

- `inputs`/`outputs` item ≤ 120 chars  
- `proposals.proposal`, `stack.choice` ≤ 160 chars  
- `stages.deliverable` ≤ 160 chars  
- `risks.evidence`, `risks.action`, each question ≤ 400 chars and ≤ 3 sentences  
- `work_order` item / `extra_checks` item ≤ 200 chars  
- `arch_questions` max 6  

---

## Who fills what (reminder)

| Step | Writes into JSON |
|---|---|
| Classify / IO extract (LLM) | `inputs`, `outputs`, risk **signals**, ambiguity topics |
| Defaults + proposals (LLM capped / code) | `proposals`, maybe `variants` |
| Composer + stack + score (code) | `stack`, `stages`, `term_ru`, `price_ru`, `runtime_excluded`, `work_order` from flags |
| Risk gate (code + optional LLM score) | `risks[]` only if applicable |
| Questions (code) | `arch_questions`, `materials` |
| Research (phase 2) | may set `mode`, `extra_checks`, `rule_draft` → orient price |
| **Render** | **template only** → plain text / later HTML |

---

## Fixed copy (template constants — not in agent JSON body)

- Banner `complex_conditions`: «Сложные условия. … нужна консультация с инженером. … ориентир, не оферта.»
- Disclaimer standard / complex (two strings)
- Section headings 0…5, column titles
- Stage labels: MVP / Тестовый показ / Полная передача
- «Ориентир:» / «Не входит в нашу цену:»

Agent must not regenerate these.
