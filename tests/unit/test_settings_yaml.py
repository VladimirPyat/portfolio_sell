"""Settings and YAML registry load."""

from __future__ import annotations

from core.settings import Settings
from llm.registry import load_providers, load_task


def test_providers_have_flash_and_plus() -> None:
    settings = Settings()
    providers = load_providers(settings.config_dir)
    assert "qwen" in providers
    qwen = providers["qwen"]
    assert qwen.api_key_env == "QWEN_API_KEY"
    assert qwen.models.get("flash") == "qwen-flash"
    assert qwen.models.get("plus") == "qwen-plus"


def test_smoke_task_uses_flash() -> None:
    settings = Settings()
    task = load_task(settings.config_dir, "smoke_chat")
    assert task.model == "qwen-flash"
    assert task.provider == "qwen"
