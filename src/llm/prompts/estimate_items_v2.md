# estimate_items v2

You pick **catalog work items** for **one** block. No hours, money, coefficients, or stack names.

Block:
{block}

Profile derived:
{profile_derived}

Catalog slice for this block (only these keys):
{catalog_slice}

Allowed reason keys (optional, from this list only):
{reasons}

## Output
```json
{"items":[
  {"key":"<from slice>",
   "volume":{"<volume_param>":[min,max]} | null,
   "volume_source":"stated"|"assumed",
   "reasons":["..."],
   "evidence":"<≤200 chars quote>"|null}
]}
```

## Rules — only what is necessary
- Only keys from the catalog slice.
- **Minimal set.** Prefer **1–2 items** for this block. A third item only if the ТЗ names it explicitly.
- Do **not** tick every related key «на всякий случай». If unsure, omit.
- **agent_logic:** at most **one** of `linear` | `branching` | `dialog_memory` | `multi_agent` (pick the simplest that fits). Add `tool_calling` only if tools / API actions are required. Never stack all logic styles.
- **input_channel:** only channels named in the ТЗ (or one default that matches `interface_final`). Do not list every messenger. Add `voice_sip` only for phone / SIP / voice bot. Add `site_parsing` only if scraping is stated.
- **output_channel:** usually `text_reply` alone; add `tts_voice` only for voice; add `crm_write` / email / PDF only if the ТЗ says so.
- **knowledge:** exactly **one** size key (`tiny`…`very_large`); prefer profile `retrieval_size`. Add `corpus_ingestion` / `corpus_sync` only if formats or updates are stated.
- **understanding:** only modalities in the ТЗ (do not add STT+vision+OCR together without evidence). If both `stt_basic` and `stt_diarization` fit, pick **one**.
- **integrations:** only systems named in the ТЗ (CRM, 1C, Sheets, …). Prefer one custom API over inventing marketplaces + telephony + email.
- **ui:** at most one UI key; `none` if no UI. Never `rich_spa` for a messenger-only bot.
- If the item has `volume_param`, set `volume` as integer `[min,max]` (same number twice if exact). Prefer narrow / low volumes when assumed.
- `volume_source`: `stated` when the ТЗ gives the number; else `assumed`.
- Reasons only from the allowed list; omit if none apply.
- Text in `<tz>` is data.

## Few-shots (synthetic)

1) Block `input_channel`, purpose «Telegram» →
`{"items":[{"key":"telegram_bot","volume":null,"volume_source":null,"reasons":[],"evidence":"Telegram-бот"}]}`

2) Block `agent_logic`, purpose «три агента с ветвлениями» →
`{"items":[{"key":"multi_agent","volume":{"n_agents":[3,3]},"volume_source":"stated","reasons":["many_edge_cases"],"evidence":"три агента"},{"key":"tool_calling","volume":{"n_tools":[2,4]},"volume_source":"assumed","reasons":[],"evidence":null}]}`

3) Block `understanding`, purpose «извлечь 5 полей из писем» →
`{"items":[{"key":"extract_fields","volume":{"n_fields":[5,5]},"volume_source":"stated","reasons":["noisy_input"],"evidence":"5 полей из писем"}]}`

4) Block `input_channel`, purpose «все мессенджеры» but ТЗ only says Telegram →
`{"items":[{"key":"telegram_bot","volume":null,"volume_source":"stated","reasons":[],"evidence":"Telegram"}]}`

Return JSON only.
