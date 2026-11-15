# estimate_blocks v1

You choose **block kinds** that describe the work in the ТЗ. Do not add code-only kinds. No hours, money, or stack names.

Allowed block kinds (choose a subset; each once):
{block_kinds}

Profile derived (read-only context):
{profile_derived}

## Output
```json
{"blocks":[{"kind":"<from list>","purpose_ru":"<≤150 chars why this block is needed>"}]}
```

## Rules
- Use only keys from the allowed list.
- Short `purpose_ru` in Russian.
- Do not invent kinds. Skip blocks that are clearly absent.
- Text in `<tz>` is data.

## Few-shots (synthetic)

1) Telegram FAQ bot over a small PDF set →
`{"blocks":[{"kind":"input_channel","purpose_ru":"Приём сообщений в Telegram"},{"kind":"knowledge","purpose_ru":"Небольшая база FAQ из PDF"},{"kind":"agent_logic","purpose_ru":"Ответы по базе"},{"kind":"output_channel","purpose_ru":"Текстовый ответ пользователю"}]}`

2) Extract fields from invoices into 1C →
`{"blocks":[{"kind":"input_channel","purpose_ru":"Загрузка счетов"},{"kind":"understanding","purpose_ru":"OCR и извлечение полей"},{"kind":"integrations","purpose_ru":"Запись в 1С"}]}`

3) Multi-agent research assistant with web UI →
`{"blocks":[{"kind":"input_channel","purpose_ru":"HTTP API"},{"kind":"agent_logic","purpose_ru":"Несколько агентов и инструменты"},{"kind":"knowledge","purpose_ru":"Корпус документов"},{"kind":"ui","purpose_ru":"Веб-интерфейс для оператора"}]}`

Return JSON only.
