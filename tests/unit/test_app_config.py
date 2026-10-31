"""Backend mode profiles (D-028): `APP_ENV` + `config/app.yaml`, prod fail-fast, CORS by mode."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.main import create_app
from core.settings import AppConfigError, Settings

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
  cors_origins: []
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


def test_tracked_prod_profile_without_site_origin_fails(no_app_env: pytest.MonkeyPatch) -> None:
    no_app_env.setenv("APP_ENV", "prod")
    with pytest.raises(AppConfigError) as exc:
        _settings()
    assert "site_origin" in str(exc.value)


def test_prod_empty_site_origin_fails_at_app_load(
    tmp_path: Path, no_app_env: pytest.MonkeyPatch
) -> None:
    cfg = _config_dir(tmp_path, PROD_WITH_ORIGIN.replace(f'"{SITE}/"', '"  "'))
    no_app_env.setenv("APP_ENV", "prod")
    with pytest.raises(AppConfigError):
        create_app(_settings(cfg))


def test_prod_cors_only_site_origin(tmp_path: Path, no_app_env: pytest.MonkeyPatch) -> None:
    cfg = _config_dir(tmp_path, PROD_WITH_ORIGIN)
    no_app_env.setenv("APP_ENV", "prod")
    settings = _settings(cfg)
    assert settings.cors_origins == [SITE]
    assert settings.log_level == "WARNING"
    client = TestClient(create_app(settings))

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
