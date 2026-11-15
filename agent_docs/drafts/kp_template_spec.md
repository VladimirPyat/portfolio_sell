# КП template spec (S2b start)

Status: DRAFT 2026-11-03. Templates: `src/proposal/templates/kp_blank.html`, `kp_plain.txt`, `kp_print.css`. Jinja2 install still pending in S2b (`uv add jinja2` after owner ✅).

## Files

| File | Role |
|---|---|
| `kp_blank.html` | Full printable blank (`output_format=html_blank`) |
| `kp_plain.txt` | Compact text (`output_format=plain_text`, S4 table row) |
| `kp_print.css` | Screen + `@media print` |

## Variants the blank covers

| Variant | How the template reacts |
|---|---|
| Normal estimate | All sections; writer slots optional |
| `decline` + reason_key | Header + reason + optional hint by key (`not_ai` / `stack_not_supported` / `illegal` / `other`) + lead CTA; **no price** |
| `simpler_possible` | Note under understanding |
| Partial out-of-scope | `understanding.out_of_scope_note` |
| Stack «либо / либо» | `alt_title` on stack row |
| Client-named tech | `client_tech[]` with verdict accept / alternative / constraint |
| PD ordinary / sensitive | `pd_block` section |
| Accuracy high / critical | `accuracy_block` + risks list |
| Open questions / deferred | Numbered list with default + price effect |
| Min price applied | Extra muted line under pricing |
| Manual review item | Banner under pricing; numbers = lower bound |
| Low confidence | Muted line (empty analogs / thin composition) |
| Unmatched block (0 h) | `blocks[].empty` muted line — no fake hours |
| Optional payment phases | `phases[]` under pricing |
| Assumptions from defaults | List under understanding |
| No infra notes | `infra` omitted if null/empty |
| No risks / PD / accuracy | Whole risks section omitted |
| Contacts optional | Telegram / email links only if set |
| Print | `kp_print.css` `@media print` |
| Plain text mode | `kp_plain.txt` — same facts, one screen |

## Slots filled by code (never LLM ₽/hours)

- profile_table, assumptions, client_tech notes, stack_rows, block titles/items, empty-block flag, risks from config fragments, pd/accuracy texts, pricing bands, phases, infra, CTA URLs, decline reason, confidence / min_applied / manual_review flags.

## Slots filled by writer LLM (short, capped)

- `writer.understanding` (≤ ~400 chars)
- `writer.solution` (≤ ~400 chars)
- per-block `purpose_ru` already from estimate_blocks; writer may only polish in S2b

## Forbidden in output (post-check)

- Digits + ₽ / «руб» / «час» from writer
- fl.ru, «база заказов», scraped bids (D-007)
- Raw analog titles / descriptions
- `above_market` / analog ratios (internal flags only)
- Raw IP, contacts, unredacted ТЗ

## Decline copy keys → Russian (config later)

- `not_ai`, `stack_not_supported`, `illegal`, `other`

## S2b wiring checklist

1. Map `EstimateResult` → view-model (no LLM in the mapper).
2. Run writer only for slots; strip / reject on forbidden patterns.
3. Render with Jinja2; attach `kp_print.css` (or inline for email).
4. Plain-text path uses `kp_plain.txt` for S4.
5. CTA always site lead form (D-023); never Bitrix webhook.
