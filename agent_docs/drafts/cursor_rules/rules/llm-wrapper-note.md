# Note for later (optional micro-edit to llm-wrapper-design.mdc)

Do **not** replace the whole rule. When S0 starts, @Planner may add a one-paragraph Context line:

- Task YAML names for this project: `assistant`, `classify_tag`, `analyse`, `architect`, `effort`, `judge`, `tag_analogs`.
- Search: Serper via httpx + provider-native tools where available (D-010); cap calls per estimate.
- Drop catalog-specific mentions (`extract_fill`, `eval_prelabel`, SQL tools) from examples when editing.

Until then the existing `llm-wrapper-design.mdc` template remains valid.
