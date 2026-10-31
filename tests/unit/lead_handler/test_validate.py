"""Pure validation: phone normalization, field rules, caps, lead ID format."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from lead_handler.config import LeadConfig, load_config
from lead_handler.ids import CROCKFORD_ALPHABET, is_lead_id, new_lead_id
from lead_handler.validate import normalize_phone, validate_lead

from .helpers import FAKE_ENV, LEAD_ID_RE, load_samples, make_app_dir

SAMPLES = load_samples()


@pytest.fixture()
def cfg(tmp_path: Path) -> LeadConfig:
    return load_config(make_app_dir(tmp_path), FAKE_ENV)


@pytest.mark.parametrize("case", SAMPLES["phone_cases"], ids=lambda c: c["input"] or "empty")
def test_normalize_phone(case: dict[str, Any], cfg: LeadConfig) -> None:
    got = normalize_phone(case["input"], cfg.phone_digits_min, cfg.phone_digits_max)
    assert got == case["expected"]


def test_phone_bounds_come_from_config(cfg: LeadConfig) -> None:
    assert (cfg.phone_digits_min, cfg.phone_digits_max) == (10, 15)


@pytest.mark.parametrize("name", sorted(SAMPLES["leads"]))
def test_valid_combinations(name: str, cfg: LeadConfig) -> None:
    form = dict(SAMPLES["leads"][name])
    result = validate_lead(form, cfg)
    assert result.lead is not None, result.invalid_fields
    assert result.lead.phone == SAMPLES["expected_phone"][name]
    for key in ("email", "telegram", "max", "name"):
        assert getattr(result.lead, key) == form.get(key, "").strip()


def test_message_crlf_normalized(cfg: LeadConfig) -> None:
    form = dict(SAMPLES["leads"]["all_contacts"])
    result = validate_lead(form, cfg)
    assert result.lead is not None
    assert "\r" not in result.lead.message
    assert result.lead.message == form["message"].replace("\r\n", "\n")


def test_missing_phone_names_field_only(cfg: LeadConfig) -> None:
    result = validate_lead({"email": "client@example.com"}, cfg)
    assert result.lead is None
    assert result.invalid_fields == ("phone",)


@pytest.mark.parametrize("bad", SAMPLES["bad_emails"])
def test_bad_email(bad: str, cfg: LeadConfig) -> None:
    result = validate_lead({"phone": "9991234567", "email": bad}, cfg)
    assert result.lead is None
    assert result.invalid_fields == ("email",)


def _email_of_length(total: int) -> str:
    domain = "@example.com"
    return "a" * (total - len(domain)) + domain


@pytest.mark.parametrize(
    ("field", "ok_value", "too_long"),
    [
        ("name", "Я" * 80, "Я" * 81),
        ("message", "м" * 1000, "м" * 1001),
        ("telegram", "t" * 64, "t" * 65),
        ("max", "m" * 64, "m" * 65),
        ("email", _email_of_length(254), _email_of_length(255)),
        ("phone", "+7 999 123-45-67" + "-" * 48, "+7 999 123-45-67" + "-" * 49),
    ],
)
def test_length_caps(field: str, ok_value: str, too_long: str, cfg: LeadConfig) -> None:
    base = {"phone": "9991234567"}
    ok = validate_lead({**base, field: ok_value}, cfg)
    assert ok.lead is not None, ok.invalid_fields
    bad = validate_lead({**base, field: too_long}, cfg)
    assert bad.lead is None
    assert bad.invalid_fields == (field,)


def test_control_characters_rejected_in_single_line_fields(cfg: LeadConfig) -> None:
    result = validate_lead({"phone": "9991234567", "name": "Ivan\nBcc: x@y.z"}, cfg)
    assert result.invalid_fields == ("name",)


def test_multiple_invalid_fields_listed(cfg: LeadConfig) -> None:
    result = validate_lead({"phone": "12", "email": "bad", "telegram": "x" * 65}, cfg)
    assert set(result.invalid_fields) == {"phone", "email", "telegram"}


def test_lead_id_format_and_date() -> None:
    now = datetime(2026, 10, 31, 23, 59, tzinfo=UTC)
    ids = {new_lead_id(now) for _ in range(200)}
    assert len(ids) > 190
    for lead_id in ids:
        assert LEAD_ID_RE.match(lead_id)
        assert is_lead_id(lead_id)
        assert lead_id.startswith("261031-")
        assert set(lead_id[7:]) <= set(CROCKFORD_ALPHABET)
    assert set(CROCKFORD_ALPHABET).isdisjoint("ILOU")


def test_lead_id_uses_utc_date() -> None:
    msk = timezone(timedelta(hours=3))
    assert new_lead_id(datetime(2026, 11, 1, 1, 0, tzinfo=msk)).startswith("261031-")
