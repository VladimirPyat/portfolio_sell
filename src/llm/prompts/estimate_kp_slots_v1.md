# estimate_kp_slots v1

Extract short client-facing inventory lines for a commercial proposal JSON.

## Rules
- Output JSON only: `{"title_subject": "...", "inputs": ["..."], "outputs": ["..."], "proposals": [{"topic":"...","proposal":"..."}]}`
- Each input/output item ≤ 120 characters; no commentary essays.
- Never invent prices, hours, rate classes, or module hour tables.
- Do not ask for or include phone, email, Telegram handle, or other contacts.
- Proposals only for genuine gaps (defaults); omit empty list if none.
- Russian language.
