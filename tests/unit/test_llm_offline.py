"""Offline LLM client tests with mocked HTTP transport."""

from __future__ import annotations

import json
import logging

import httpx
import openai._base_client as openai_base_client
import pytest

from core.settings import Settings
from llm.client import LazyTaskClient, LlmUnavailable, create_task_client
from llm.errors import LlmConfigError, LlmProviderRejected, LlmTransportError


def _completion_payload(content: str = "pong") -> dict:
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 0,
        "model": "qwen-flash",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 2,
            "total_tokens": 12,
        },
    }


def test_smoke_chat_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QWEN_API_KEY", "test-key-not-real")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "qwen-flash"
        return httpx.Response(200, json=_completion_payload("ok-smoke"))

    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport)
    settings = Settings()
    client = create_task_client("smoke_chat", settings=settings, http_client=http_client)
    result = client.chat("ping")
    assert result.text == "ok-smoke"
    assert result.model == "qwen-flash"
    assert result.provider == "qwen"
    assert result.total_tokens == 12
    http_client.close()


def test_smoke_chat_is_text_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QWEN_API_KEY", "test-key-not-real")
    bodies: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json=_completion_payload("ok"))

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = create_task_client("smoke_chat", settings=Settings(), http_client=http_client)
    result = client.chat("ping")
    assert "response_format" not in bodies[0]
    assert [m["role"] for m in bodies[0]["messages"]] == ["system", "user"]
    assert result.prompt_version == "smoke_chat_v1"
    http_client.close()


# ---- Stage 1: multi-message + JSON mode + retries (tester_1 §1) ------------------------------


def _json_client(
    monkeypatch: pytest.MonkeyPatch, handler, task: str = "assistant_answer"
):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("QWEN_API_KEY", "test-key-not-real")
    # Keep the SDK's own retry backoff instant; the client's own sleep is injected below.
    monkeypatch.setattr(openai_base_client.time, "sleep", lambda _s: None)
    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = create_task_client(task, settings=Settings(), http_client=http_client)
    sleeps: list[float] = []
    client._sleep = sleeps.append
    return client, sleeps


def test_multi_message_order_system_first_and_json_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    bodies: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json=_completion_payload('{"answered": false}'))

    client, _ = _json_client(monkeypatch, handler)
    msgs = [{"role": "user", "content": "u1"}, {"role": "assistant", "content": "a1"},
            {"role": "user", "content": "u2"}]
    result = client.chat_messages(msgs, prompt_vars={"kb_context": "KB_CTX_X",
                                                     "site_map": "SITE_MAP_X"})
    body = bodies[0]
    assert [m["role"] for m in body["messages"]] == ["system", "user", "assistant", "user"]
    assert [m["content"] for m in body["messages"][1:]] == ["u1", "a1", "u2"]
    assert body["response_format"] == {"type": "json_object"}
    system = body["messages"][0]["content"]
    assert "KB_CTX_X" in system and "SITE_MAP_X" in system
    assert "{kb_context}" not in system and "{site_map}" not in system
    assert '"answered": true' in system  # JSON example braces untouched
    assert body["model"] == "qwen-flash"
    assert result.prompt_version == "assistant_answer_v2"
    assert result.prompt_tokens == 10 and result.completion_tokens == 2


def test_json_mode_override_off(monkeypatch: pytest.MonkeyPatch) -> None:
    bodies: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json=_completion_payload("x"))

    client, _ = _json_client(monkeypatch, handler, task="assistant_classify")
    client.chat_messages([{"role": "user", "content": "u"}], json_mode=False)
    assert "response_format" not in bodies[0]


def test_unavailable_after_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(503, json={"error": {"message": "overloaded"}})

    client, sleeps = _json_client(monkeypatch, handler)
    with pytest.raises(LlmUnavailable):
        client.chat_messages([{"role": "user", "content": "u"}])
    assert len(sleeps) == client.task.retries - 1 == 2
    # SDK-internal retries are off: exactly one HTTP call per configured attempt.
    assert calls["n"] == client.task.retries == 3


def test_sdk_retries_disabled_without_sdk_sleep_patch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QWEN_API_KEY", "test-key-not-real")
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(503, json={"error": {"message": "overloaded"}})

    def sdk_sleep(_s: float) -> None:
        raise AssertionError("SDK retry backoff must not run")

    monkeypatch.setattr(openai_base_client.time, "sleep", sdk_sleep)
    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = create_task_client("assistant_classify", settings=Settings(), http_client=http_client)
    client._sleep = lambda _s: None
    assert client._client.max_retries == 0
    with pytest.raises(LlmUnavailable):
        client.chat_messages([{"role": "user", "content": "u"}])
    assert calls["n"] == client.task.retries
    http_client.close()


def test_timeout_error_retried_exactly_n_times(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.ReadTimeout("slow provider", request=request)

    client, sleeps = _json_client(monkeypatch, handler)
    with pytest.raises(LlmUnavailable):
        client.chat_messages([{"role": "user", "content": "u"}])
    assert calls["n"] == client.task.retries == 3
    assert len(sleeps) == 2


@pytest.mark.parametrize("task", ["assistant_classify", "assistant_answer", "smoke_chat"])
def test_request_timeout_from_task_yaml(monkeypatch: pytest.MonkeyPatch, task: str) -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.extensions["timeout"])
        return httpx.Response(200, json=_completion_payload('{"ok": 1}'))

    client, _ = _json_client(monkeypatch, handler, task=task)
    assert client.task.timeout_s == 30
    client.chat_messages([{"role": "user", "content": "u"}])
    assert seen and all(v == 30 for v in seen[0].values())


def test_task_timeout_override_and_validation(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    from llm.registry import DEFAULT_TIMEOUT_S, load_task

    llm_dir = tmp_path / "llm"
    llm_dir.mkdir()
    base = "provider: qwen\nmodel: qwen-flash\nprompt: smoke_chat_v1.md\n"
    (llm_dir / "t_default.yaml").write_text(base, encoding="utf-8")
    (llm_dir / "t_custom.yaml").write_text(base + "timeout_s: 7\n", encoding="utf-8")
    (llm_dir / "t_zero.yaml").write_text(base + "timeout_s: 0\n", encoding="utf-8")
    assert load_task(tmp_path, "t_default").timeout_s == DEFAULT_TIMEOUT_S == 30
    assert load_task(tmp_path, "t_custom").timeout_s == 7
    with pytest.raises(LlmConfigError, match="timeout_s"):
        load_task(tmp_path, "t_zero")

    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.extensions["timeout"])
        return httpx.Response(200, json=_completion_payload("ok"))

    from llm.client import LlmClient
    from llm.registry import load_providers

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = LlmClient(
        provider=load_providers(Settings().config_dir)["qwen"],
        task=load_task(tmp_path, "t_custom"),
        api_key="test-key-not-real",
        system_prompt="sys",
        http_client=http_client,
    )
    client.chat("ping")
    assert all(v == 7 for v in seen[0].values())
    http_client.close()


def test_non_retryable_4xx_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(401, json={"error": {"message": "bad key"}})

    client, sleeps = _json_client(monkeypatch, handler)
    with pytest.raises(LlmProviderRejected):
        client.chat_messages([{"role": "user", "content": "u"}])
    assert calls["n"] == 1 and sleeps == []


def test_retry_then_success(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("boom")
        return httpx.Response(200, json=_completion_payload('{"ok": 1}'))

    client, _ = _json_client(monkeypatch, handler)
    assert client.chat_messages([{"role": "user", "content": "u"}]).text == '{"ok": 1}'


def test_no_bodies_in_logs(monkeypatch: pytest.MonkeyPatch,
                           caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    state = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        state["n"] += 1
        if state["n"] == 1:
            return httpx.Response(500, json={"error": {"message": "PROVIDER_SECRET_MSG"}})
        return httpx.Response(200, json=_completion_payload("REPLY_BODY_MARKER"))

    client, _ = _json_client(monkeypatch, handler)
    client.chat_messages([{"role": "user", "content": "USER_BODY_MARKER"}],
                         prompt_vars={"kb_context": "KB_BODY_MARKER", "site_map": ""})
    blob = "\n".join(r.getMessage() for r in caplog.records)
    for marker in ("USER_BODY_MARKER", "REPLY_BODY_MARKER", "KB_BODY_MARKER",
                   "PROVIDER_SECRET_MSG", "test-key-not-real"):
        assert marker not in blob
    assert "llm_ok" in blob and "prompt=assistant_answer_v2" in blob


def test_lazy_client_without_key_raises_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("QWEN_API_KEY", raising=False)
    base = Settings()
    settings = Settings.model_construct(qwen_api_key=None, config_dir=base.config_dir,
                                        repo_root=base.repo_root)
    lazy = LazyTaskClient("assistant_classify", settings)  # type: ignore[arg-type]
    with pytest.raises(LlmConfigError):
        lazy.chat_messages([{"role": "user", "content": "u"}])


def test_assistant_task_yamls() -> None:
    from llm.registry import load_task

    cfg = Settings().config_dir
    for name, version in (("assistant_classify", "assistant_classify_v1"),
                          ("assistant_answer", "assistant_answer_v2")):
        task = load_task(cfg, name)
        assert task.response_format == "json_object"
        assert task.prompt_version == version
        assert task.provider == "qwen"


def test_missing_key_fail_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("QWEN_API_KEY", raising=False)
    base = Settings()
    settings = Settings.model_construct(
        qwen_api_key=None,
        config_dir=base.config_dir,
        repo_root=base.repo_root,
    )
    with pytest.raises(LlmConfigError, match="QWEN_API_KEY"):
        create_task_client("smoke_chat", settings=settings)


def test_provider_model_alias_resolved(monkeypatch: pytest.MonkeyPatch) -> None:
    from llm.config import ProviderConfig

    provider = ProviderConfig(
        name="qwen",
        base_url="https://example.test/v1",
        default_model="qwen-flash",
        api_key_env="QWEN_API_KEY",
        models={"flash": "qwen-flash", "plus": "qwen-plus"},
    )
    assert provider.resolve_model("flash") == "qwen-flash"
    assert provider.resolve_model("qwen-plus") == "qwen-plus"
    assert provider.resolve_model("qwen-flash") == "qwen-flash"
    with pytest.raises(LlmConfigError):
        provider.resolve_model("unknown-model")


def test_transport_error_is_unavailable_alias() -> None:
    assert issubclass(LlmUnavailable, LlmTransportError) or LlmUnavailable is LlmTransportError
