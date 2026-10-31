"""Metadata log: one line per outcome; no field values, IP or password in logs / state."""

from __future__ import annotations

import os
import re
import stat
from collections.abc import Callable
from pathlib import Path

import pytest

from lead_handler.app import LeadApp

from .helpers import (
    CLIENT_IP,
    FAKE_ENV,
    FAKE_PASSWORD,
    Clock,
    FakeSender,
    Response,
    call,
    environ,
    make_app,
    make_app_dir,
    meta_lines,
    non_spool_state_files,
    pd_samples,
    post,
    smtp_down,
    spool_files,
    state_dir,
    valid_form,
)

PD = pd_samples()
NORMALIZED_PHONE = "+" + re.sub(r"\D", "", PD["phone"])


def _pd_form(clock: Clock, **extra: str) -> dict[str, str]:
    return valid_form(clock, **{**PD, **extra})


def _forbidden_values() -> list[str]:
    values = [v for v in PD.values() if v]
    values += [NORMALIZED_PHONE, NORMALIZED_PHONE.lstrip("+"), CLIENT_IP, FAKE_PASSWORD,
               FAKE_ENV["LEAD_SMTP_USER"], FAKE_ENV["LEAD_MAIL_TO"]]
    return values


Scenario = Callable[[LeadApp, Clock], Response]


def _limit(app: LeadApp, clock: Clock) -> Response:
    return post(app, _pd_form(clock))


SCENARIOS: dict[str, tuple[dict[str, str | None], FakeSender | None, Scenario, int, str]] = {
    "sent": ({}, None, lambda a, c: post(a, _pd_form(c)), 200, "sent"),
    "spooled": ({}, smtp_down(), lambda a, c: post(a, _pd_form(c)), 200, "spooled"),
    "spam_honeypot": ({}, None, lambda a, c: post(a, _pd_form(c, website="x")), 200, "spam"),
    "spam_fast": ({}, None, lambda a, c: post(
        a, _pd_form(c, form_ts=str(int(c.now.timestamp() * 1000)))), 200, "spam"),
    "invalid": ({}, None, lambda a, c: post(a, _pd_form(c, email="bad@@x")), 400, "invalid"),
    "consent_required": ({}, None, lambda a, c: post(a, _pd_form(c, consent="")), 400,
                         "consent_required"),
    "forbidden": ({}, None, lambda a, c: post(a, _pd_form(c), origin="http://evil.example"),
                  403, "forbidden"),
    "unavailable": ({"LEAD_SMTP_PASSWORD": None}, None, lambda a, c: post(a, _pd_form(c)),
                    503, "unavailable"),
    "unavailable_prod_origin": ({"APP_ENV": "prod", "LEAD_SITE_ORIGIN": ""}, None,
                                lambda a, c: post(a, _pd_form(c), https=True), 503,
                                "unavailable"),
    "method_not_allowed": ({}, None, lambda a, c: call(a, environ(method="GET")), 405,
                           "method_not_allowed"),
    "body_too_large": ({"LEAD_MAX_BODY_BYTES": "32"}, None, lambda a, c: post(a, _pd_form(c)),
                       413, "invalid"),
}


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_one_meta_line_per_outcome_without_pd(name: str, tmp_path: Path) -> None:
    overrides, sender, scenario, status, event = SCENARIOS[name]
    app_dir = make_app_dir(tmp_path)
    app, _, clock = make_app(app_dir, sender=sender, env_overrides=overrides)
    resp = scenario(app, clock)
    assert resp.status == status, resp.body
    lines = meta_lines(app_dir)
    assert len(lines) == 1, lines
    assert lines[0]["event"] == event
    assert "ts" in lines[0]
    _assert_no_pd(app_dir)


def test_limit_outcome_logged_once(tmp_path: Path) -> None:
    app_dir = make_app_dir(tmp_path)
    app, _, clock = make_app(app_dir)
    for _ in range(3):
        _limit(app, clock)
    before = len(meta_lines(app_dir))
    assert _limit(app, clock).status == 429
    lines = meta_lines(app_dir)
    assert len(lines) == before + 1
    assert lines[-1]["event"] == "limit"
    _assert_no_pd(app_dir)


def test_retry_and_expired_lines_have_no_pd(tmp_path: Path) -> None:
    app_dir = make_app_dir(tmp_path)
    down = smtp_down()
    app, _, clock = make_app(app_dir, sender=down)
    post(app, _pd_form(clock))
    post(app, _pd_form(clock))
    clock.advance(days=15)
    down.fail = None
    post(app, _pd_form(clock))
    down.fail = TimeoutError()
    post(app, _pd_form(clock))
    down.fail = None
    post(app, _pd_form(clock))
    events = [line["event"] for line in meta_lines(app_dir)]
    assert events == ["spooled", "retry_failed", "spooled", "expired", "expired", "sent",
                      "spooled", "retry_sent", "sent"]
    _assert_no_pd(app_dir)


def test_spool_does_hold_the_lead(tmp_path: Path) -> None:
    """Positive control: the PD scan would see values if they were written."""
    app_dir = make_app_dir(tmp_path)
    app, _, clock = make_app(app_dir, sender=smtp_down())
    post(app, _pd_form(clock))
    (spooled,) = spool_files(app_dir)
    raw = spooled.read_text(encoding="utf-8")
    assert PD["email"] in raw and NORMALIZED_PHONE in raw
    assert CLIENT_IP not in raw


def test_invalid_log_lists_field_names_only(tmp_path: Path) -> None:
    app_dir = make_app_dir(tmp_path)
    app, _, clock = make_app(app_dir)
    post(app, _pd_form(clock, email="broken-address", phone="12"))
    line = meta_lines(app_dir)[-1]
    assert sorted(line["fields"]) == ["email", "phone"]
    assert "broken-address" not in (state_dir(app_dir) / "meta.log").read_text(encoding="utf-8")


def test_meta_log_file_private(tmp_path: Path) -> None:
    app_dir = make_app_dir(tmp_path)
    app, _, clock = make_app(app_dir)
    post(app, _pd_form(clock))
    log = state_dir(app_dir) / "meta.log"
    assert stat.S_IMODE(os.stat(log).st_mode) == 0o600


def _assert_no_pd(app_dir: Path) -> None:
    files = non_spool_state_files(app_dir)
    assert files, "expected at least the meta log"
    for path in files:
        raw = path.read_text(encoding="utf-8", errors="replace")
        for value in _forbidden_values():
            assert value not in raw, f"{value!r} leaked into {path.name}"
