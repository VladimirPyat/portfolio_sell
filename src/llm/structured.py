"""Общий разбор JSON-ответа модели и один repair-вызов (политика fallback — у вызывающего)."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from llm.ports import ChatModel, LlmResponse

REPAIR_MESSAGE = "Return only valid JSON matching the schema."
_FENCE = re.compile(r"\A```[a-zA-Z]*\s*\n?(.*?)\n?```\s*\Z", re.S)

M = TypeVar("M", bound=BaseModel)


def parse_json_model(model: type[M], text: str) -> M | None:
    """Строгий разбор: один JSON-объект по схеме `model`; markdown-fence допускается.

    Returns:
        Экземпляр модели или `None`, если JSON/схема невалидны.
    """
    raw = text.strip()
    fenced = _FENCE.match(raw)
    if fenced:
        raw = fenced.group(1).strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    try:
        return model.model_validate(data)
    except ValidationError:
        return None


def call_json_with_repair(
    client: ChatModel,
    model: type[M],
    messages: list[dict[str, str]],
    prompt_vars: Mapping[str, str],
    *,
    on_response: Callable[[LlmResponse], None] | None = None,
    repair_message: str = REPAIR_MESSAGE,
) -> M | None:
    """Один вызов + не более одного repair; `None`, если после repair всё ещё невалидно.

    Учёт токенов/метаданных — через `on_response` (вызывается после каждого ответа).
    Доменный fallback (classify → site_kb и т.п.) остаётся у вызывающего.
    """
    resp = client.chat_messages(messages, prompt_vars=prompt_vars)
    if on_response is not None:
        on_response(resp)
    parsed = parse_json_model(model, resp.text)
    if parsed is not None:
        return parsed
    repair = messages + [
        {"role": "assistant", "content": resp.text},
        {"role": "user", "content": repair_message},
    ]
    resp = client.chat_messages(repair, prompt_vars=prompt_vars)
    if on_response is not None:
        on_response(resp)
    return parse_json_model(model, resp.text)
