"""Backend mode profiles (D-028): `APP_ENV` + `config/app.yaml`, prod fail-fast, CORS by mode."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.main import create_app
from core.settings import AppConfigError, AppProfile, Settings
from tests.chat_support import make_settings, profile_dict, write_config

REPO = Path(__file__).resolve().parents[2]
SITE = "https://agents-lab.ru"

PROD_WITH_ORIGIN = f"""\
dev:
  log_level: INFO
  chat_limit_per_day: 20
  estimate_limit_per_day: 1
  cors_origins:
    - "*"
  site_origin: ""
prod:
  log_level: WARNING
  chat_limit_per_day: 20
  estimate_limit_per_day: 1
  cors_origins:
    - "{SITE}"
  site_origin: "{SITE}/"
"""


@pytest.fixture()
def no_app_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    monkeypatch.delenv("APP_ENV", raising=False)
    return monkeypatch


def _settings(config_dir: Path | None = None) -> Settings:
    kwargs: dict[str, object] = {"_env_file": None}
    if config_dir is not None:
        kwargs["config_dir"] = config_dir
    return Settings(**kwargs)  # type: ignore[arg-type]


def _config_dir(tmp_path: Path, text: str) -> Path:
    cfg = tmp_path / "config"
    cfg.mkdir()
    (cfg / "app.yaml").write_text(text, encoding="utf-8")
    return cfg


def test_dev_profile_defaults(no_app_env: pytest.MonkeyPatch) -> None:
    s = _settings()
    assert s.app_env == "dev"
    assert s.config_dir == REPO / "config"
    assert s.chat_limit_per_day == 20
    assert s.estimate_limit_per_day == 1
    assert s.cors_origins == ["*"]
    assert s.log_level == "INFO"


def test_tracked_prod_profile_loads_with_cors_list(no_app_env: pytest.MonkeyPatch) -> None:
    no_app_env.setenv("APP_ENV", "prod")
    s = _settings()
    assert s.cors_origins == [
        "https://www.agents-lab.ru",
        "https://agents-lab.ru",
    ]
    assert s.profile.site_origin == "https://www.agents-lab.ru"
    assert s.profile.ip.source == "trusted_proxy"


def test_prod_empty_site_origin_fails_at_app_load(
    tmp_path: Path, no_app_env: pytest.MonkeyPatch
) -> None:
    cfg = _config_dir(tmp_path, PROD_WITH_ORIGIN.replace(f'"{SITE}/"', '"  "'))
    no_app_env.setenv("APP_ENV", "prod")
    with pytest.raises(AppConfigError):
        create_app(_settings(cfg))


def test_prod_cors_uses_configured_list(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    cfg = _config_dir(tmp_path, PROD_WITH_ORIGIN)
    no_app_env.setenv("APP_ENV", "prod")
    settings = _settings(cfg)
    assert settings.cors_origins == [SITE]
    assert settings.log_level == "WARNING"
    # Stub LLM factory: temp config_dir has no llm/*.yaml; CORS test must not hit providers.
    client = TestClient(create_app(settings, llm_factory=lambda _task: None))  # type: ignore[arg-type,return-value]

    ok = client.options("/health", headers={
        "Origin": SITE, "Access-Control-Request-Method": "GET"})
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == SITE

    bad = client.options("/health", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert bad.status_code == 400
    assert "access-control-allow-origin" not in bad.headers

    simple = client.get("/health", headers={"Origin": "https://evil.example"})
    assert simple.status_code == 200
    assert "access-control-allow-origin" not in simple.headers
    assert client.get("/health", headers={"Origin": SITE}).headers[
        "access-control-allow-origin"] == SITE


def test_prod_cors_list_both_origins_no_collapse(
    tmp_path: Path, no_app_env: pytest.MonkeyPatch
) -> None:
    www = "https://www.agents-lab.ru"
    apex = "https://agents-lab.ru"
    text = PROD_WITH_ORIGIN.replace(
        f'  cors_origins:\n    - "{SITE}"\n  site_origin: "{SITE}/"',
        f'  cors_origins:\n    - "{www}"\n    - "{apex}"\n  site_origin: "{www}"',
    )
    cfg = _config_dir(tmp_path, text)
    no_app_env.setenv("APP_ENV", "prod")
    settings = _settings(cfg)
    assert settings.cors_origins == [www, apex]
    client = TestClient(create_app(settings, llm_factory=lambda _task: None))  # type: ignore[arg-type,return-value]
    for origin in (www, apex):
        resp = client.options("/health", headers={
            "Origin": origin, "Access-Control-Request-Method": "GET"})
        assert resp.status_code == 200
        assert resp.headers["access-control-allow-origin"] == origin


def test_dev_cors_any_origin_without_credentials(no_app_env: pytest.MonkeyPatch) -> None:
    client = TestClient(create_app(_settings()))
    resp = client.options("/health", headers={
        "Origin": "http://127.0.0.1:5500", "Access-Control-Request-Method": "GET"})
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "*"
    assert "access-control-allow-credentials" not in resp.headers
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("value", ["staging", "PROD", "production", "test"])
def test_invalid_app_env_rejected(value: str, no_app_env: pytest.MonkeyPatch) -> None:
    no_app_env.setenv("APP_ENV", value)
    with pytest.raises(ValidationError):
        _settings()


def test_unknown_profile_key_rejected(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    cfg = _config_dir(tmp_path, PROD_WITH_ORIGIN.replace("  site_origin: \"\"\n",
                                                         "  site_origin: \"\"\n  bitrix: x\n", 1))
    with pytest.raises(AppConfigError):
        _settings(cfg)


# ---- Stage 1 sections (tester_1 §1: test_app_config extension) -------------------------------

S1_SECTIONS = ("limits", "chat", "kb", "ip", "traces")


@pytest.mark.parametrize("app_env", ["dev", "prod"])
def test_tracked_app_yaml_has_s1_sections(app_env: str) -> None:
    data = yaml.safe_load((REPO / "config" / "app.yaml").read_text(encoding="utf-8"))
    for section in S1_SECTIONS:
        assert section in data[app_env], f"{app_env} lacks {section}"
    profile = AppProfile.model_validate(data[app_env])
    assert profile.chat.max_message_chars == 1000
    assert profile.chat.history_max_messages == 40
    assert profile.chat.session_ttl_minutes == 120
    assert profile.kb.lead_form_path == "/lead.html"
    if app_env == "dev":
        assert profile.ip.source == "direct"
    else:
        assert profile.ip.source == "trusted_proxy"
        assert profile.ip.trusted_proxies
        assert profile.site_origin == "https://www.agents-lab.ru"
        assert "https://www.agents-lab.ru" in profile.cors_origins
        assert "https://agents-lab.ru" in profile.cors_origins
    assert profile.traces.retention_days == 30
    assert profile.limits.day_timezone == "Europe/Moscow"
    assert profile.chat.log_session_id is False


def test_s1_sections_load_in_dev_and_prod(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    dev = make_settings(tmp_path / "d", app_env="dev")
    prod = make_settings(tmp_path / "p", app_env="prod")
    for s in (dev, prod):
        assert s.profile.chat.max_message_chars == 1000
        assert s.profile.kb.max_entries == 6
        assert str(s.day_timezone) == "Europe/Moscow"
        assert s.traces_dir.is_absolute()
        assert s.kb_content_dir.is_dir()
    assert prod.cors_origins == ["https://agents-lab.example"]


def _yaml_with(tmp_path: Path, **overrides: object) -> Path:
    dev = profile_dict(traces_dir=tmp_path / "traces")
    for dotted, value in overrides.items():
        section, _, key = dotted.partition("__")
        if key:
            dev[section][key] = value  # type: ignore[index]
        else:
            dev[section] = value
    prod = dict(
        dev,
        site_origin="https://agents-lab.example",
        cors_origins=["https://agents-lab.example"],
    )
    return write_config(tmp_path, dev, prod)


def test_ru_proxy_hash_rejected(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(AppConfigError, match="ru_proxy_hash"):
        _settings(_yaml_with(tmp_path, ip__source="ru_proxy_hash"))


def test_unknown_ip_source_rejected(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(AppConfigError):
        _settings(_yaml_with(tmp_path, ip__source="header_magic"))


def test_chat_limit_zero_rejected(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(AppConfigError):
        _settings(_yaml_with(tmp_path, chat_limit_per_day=0))


def test_estimate_limit_zero_accepted(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    s = _settings(_yaml_with(tmp_path, estimate_limit_per_day=0))
    assert s.estimate_limit_per_day == 0


def test_bad_timezone_rejected(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(AppConfigError, match="timezone"):
        _settings(_yaml_with(tmp_path, limits__day_timezone="Mars/Olympus_Mons"))


def test_bad_trusted_proxy_rejected(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(AppConfigError):
        _settings(_yaml_with(tmp_path, ip__trusted_proxies=["not-an-ip"]))


def test_trusted_proxy_requires_non_empty_list(
    tmp_path: Path, no_app_env: pytest.MonkeyPatch
) -> None:
    with pytest.raises(AppConfigError, match="trusted_proxies"):
        _settings(_yaml_with(tmp_path, ip__source="trusted_proxy", ip__trusted_proxies=[]))


def test_unknown_key_in_s1_section_rejected(
    tmp_path: Path, no_app_env: pytest.MonkeyPatch
) -> None:
    with pytest.raises(AppConfigError):
        _settings(_yaml_with(tmp_path, chat__history_forever=True))


def test_log_session_id_allowed_in_dev(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    s = _settings(_yaml_with(tmp_path, chat__log_session_id=True))
    assert s.profile.chat.log_session_id is True


def test_log_session_id_rejected_in_prod(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    cfg = _yaml_with(tmp_path, chat__log_session_id=True)
    no_app_env.setenv("APP_ENV", "prod")
    with pytest.raises(AppConfigError, match="log_session_id"):
        _settings(cfg)


def test_lead_form_path_must_be_root_absolute(
    tmp_path: Path, no_app_env: pytest.MonkeyPatch
) -> None:
    with pytest.raises(AppConfigError):
        _settings(_yaml_with(tmp_path, kb__lead_form_path="//evil.example/lead"))
