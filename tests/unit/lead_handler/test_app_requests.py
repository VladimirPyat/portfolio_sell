"""WSGI request flow: fields, anti-spam, origin per profile, responses (SMTP mocked)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from urllib.parse import urlencode

import pytest

from lead_handler.app import LeadApp

from .helpers import (
    DEV_ORIGIN,
    LEAD_ID_RE,
    PROD_ORIGIN,
    Clock,
    FakeSender,
    call,
    environ,
    events,
    load_samples,
    make_app,
    make_app_dir,
    meta_lines,
    post,
    spool_files,
    valid_form,
)

SAMPLES = load_samples()


@pytest.fixture()
def app_dir(tmp_path: Path) -> Path:
    return make_app_dir(tmp_path)


# --- fields ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(SAMPLES["leads"]))
def test_contact_combinations_accepted(name: str, app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    lead = SAMPLES["leads"][name]
    resp = post(app, valid_form(clock, **lead))
    assert resp.status == 200, resp.body
    assert resp.json["ok"] is True
    assert LEAD_ID_RE.match(resp.json["lead_id"])
    assert len(sender.messages) == 1
    body = sender.messages[0].get_content()
    assert f"Телефон: {SAMPLES['expected_phone'][name]}" in body
    for key in ("email", "telegram", "max", "name"):
        if key in lead:
            assert lead[key] in body


def test_missing_phone_invalid_without_values(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    form = valid_form(clock, phone="", email="echo-check@example.com")
    resp = post(app, form)
    assert resp.status == 400
    assert resp.json == {"ok": False, "error": "invalid", "fields": ["phone"]}
    assert b"echo-check" not in resp.body
    assert sender.calls == 0


def test_bad_email_invalid(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    resp = post(app, valid_form(clock, email="not-an-email"))
    assert resp.status == 400
    assert resp.json == {"ok": False, "error": "invalid", "fields": ["email"]}
    assert b"not-an-email" not in resp.body


@pytest.mark.parametrize(
    ("field", "value"),
    [("name", "N" * 81), ("message", "M" * 1001), ("telegram", "T" * 65), ("max", "X" * 65)],
)
def test_length_caps_via_http(field: str, value: str, app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    resp = post(app, valid_form(clock, **{field: value}))
    assert resp.status == 400
    assert resp.json["fields"] == [field]


@pytest.mark.parametrize("consent", [None, "", "  "])
def test_consent_required(consent: str | None, app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    form = valid_form(clock)
    if consent is None:
        form.pop("consent")
    else:
        form["consent"] = consent
    resp = post(app, form)
    assert resp.status == 400
    assert resp.json == {"ok": False, "error": "consent_required"}
    assert sender.calls == 0


# --- anti-spam ------------------------------------------------------------------------


def _assert_silent_spam(app_dir: Path, resp_json: dict[str, object], calls: int) -> None:
    assert resp_json["ok"] is True
    assert LEAD_ID_RE.match(str(resp_json["lead_id"]))
    assert calls == 0
    assert spool_files(app_dir) == []
    assert events(app_dir)[-1] == "spam"


def test_honeypot_silent_ok_not_counted(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    for _ in range(5):
        resp = post(app, valid_form(clock, website="http://spam.example"))
        assert resp.status == 200
        _assert_silent_spam(app_dir, resp.json, sender.calls)
    # Spam did not consume the per-IP limit: 3 real leads still pass.
    for _ in range(3):
        assert post(app, valid_form(clock)).json["ok"] is True
    assert sender.calls == 3


@pytest.mark.parametrize(
    "offset",
    [timedelta(seconds=1), timedelta(hours=24, seconds=5), timedelta(seconds=-60)],
    ids=["too_fast", "too_old", "future"],
)
def test_form_ts_out_of_window_is_spam(offset: timedelta, app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    ts = str(int((clock.now - offset).timestamp() * 1000))
    resp = post(app, valid_form(clock, form_ts=ts))
    _assert_silent_spam(app_dir, resp.json, sender.calls)


def test_form_ts_garbage_is_spam(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    resp = post(app, valid_form(clock, form_ts="abc"))
    _assert_silent_spam(app_dir, resp.json, sender.calls)


@pytest.mark.parametrize("seconds", [3, 23 * 3600])
def test_form_ts_inside_window_accepted(seconds: int, app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    ts = str(int((clock.now - timedelta(seconds=seconds)).timestamp() * 1000))
    assert post(app, valid_form(clock, form_ts=ts)).json["ok"] is True
    assert sender.calls == 1


def test_missing_form_ts_accepted_no_js(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    form = valid_form(clock)
    form.pop("form_ts")
    resp = post(app, form, accept_json=False)
    assert resp.status == 303
    assert resp.headers["Location"] == "/thanks.html"
    assert sender.calls == 1
    assert events(app_dir) == ["sent"]


def test_missing_form_ts_still_checks_honeypot(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    form = valid_form(clock, website="x")
    form.pop("form_ts")
    assert post(app, form).json["ok"] is True
    assert sender.calls == 0
    assert events(app_dir) == ["spam"]


# --- origin ---------------------------------------------------------------------------


@pytest.mark.parametrize("origin", [DEV_ORIGIN, "http://localhost:5500"])
def test_dev_localhost_origins_pass(origin: str, app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    assert post(app, valid_form(clock), origin=origin).status == 200


def test_dev_referer_fallback(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    resp = post(app, valid_form(clock), origin=None, referer=f"{DEV_ORIGIN}/lead.html")
    assert resp.status == 200


@pytest.mark.parametrize(
    ("origin", "referer"),
    [
        ("http://evil.example", None),
        ("http://127.0.0.1:8080", None),
        (PROD_ORIGIN, None),
        (None, None),
        (None, "http://evil.example/lead.html"),
        ("null", None),
    ],
)
def test_dev_other_origins_forbidden(origin: str | None, referer: str | None,
                                     app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    resp = post(app, valid_form(clock), origin=origin, referer=referer)
    assert resp.status == 403
    assert resp.json == {"ok": False, "error": "forbidden"}
    assert sender.calls == 0


def _prod(app_dir: Path, **overrides: str | None) -> tuple[LeadApp, FakeSender, Clock]:
    return make_app(app_dir, env_overrides={"APP_ENV": "prod", **overrides})


def test_prod_site_origin_https_ok(app_dir: Path) -> None:
    app, sender, clock = _prod(app_dir)
    resp = post(app, valid_form(clock), origin=PROD_ORIGIN, https=True)
    assert resp.status == 200
    assert sender.calls == 1


def test_prod_referer_fallback(app_dir: Path) -> None:
    app, _, clock = _prod(app_dir)
    resp = post(app, valid_form(clock), origin=None, referer=f"{PROD_ORIGIN}/lead.html",
                https=True)
    assert resp.status == 200


@pytest.mark.parametrize("origin", [DEV_ORIGIN, "http://localhost:5500", "https://evil.example"])
def test_prod_only_site_origin(origin: str, app_dir: Path) -> None:
    app, _, clock = _prod(app_dir)
    resp = post(app, valid_form(clock), origin=origin, https=True)
    assert resp.status == 403
    assert resp.json["error"] == "forbidden"


def test_prod_require_https_rejects_plain_http_request(app_dir: Path) -> None:
    app, sender, clock = _prod(app_dir)
    resp = post(app, valid_form(clock), origin=PROD_ORIGIN, https=False)
    assert resp.status == 403
    assert sender.calls == 0


def test_prod_require_https_rejects_http_site_origin(app_dir: Path) -> None:
    app, _, clock = _prod(app_dir, LEAD_SITE_ORIGIN="http://agents-lab.test")
    resp = post(app, valid_form(clock), origin="http://agents-lab.test", https=False)
    assert resp.status == 403
    assert resp.json["error"] == "forbidden"


def test_prod_empty_site_origin_unavailable(app_dir: Path) -> None:
    app, sender, clock = _prod(app_dir, LEAD_SITE_ORIGIN="")
    resp = post(app, valid_form(clock), origin=PROD_ORIGIN, https=True)
    assert resp.status == 503
    assert resp.json == {"ok": False, "error": "unavailable"}
    assert sender.calls == 0


# --- responses ------------------------------------------------------------------------


def test_json_success_shape(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    resp = post(app, valid_form(clock))
    assert set(resp.json) == {"ok", "lead_id"}
    assert resp.headers["Content-Type"].startswith("application/json")
    assert resp.headers["Cache-Control"] == "no-store"


def test_no_js_success_redirects(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    resp = post(app, valid_form(clock), accept_json=False)
    assert resp.status == 303
    assert resp.headers["Location"] == "/thanks.html"


@pytest.mark.parametrize(
    ("mutate", "status"),
    [
        ({"phone": ""}, 400),
        ({"consent": ""}, 400),
    ],
)
def test_no_js_error_page_links_back(mutate: dict[str, str], status: int, app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    resp = post(app, valid_form(clock, **mutate), accept_json=False)
    assert resp.status == status
    assert resp.headers["Content-Type"].startswith("text/html")
    assert 'href="/lead.html"' in resp.text


def test_no_js_forbidden_and_unavailable_pages(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    forbidden = post(app, valid_form(clock), origin="http://evil.example", accept_json=False)
    assert forbidden.status == 403
    assert 'href="/lead.html"' in forbidden.text
    app2, _, clock2 = make_app(app_dir, env_overrides={"LEAD_SMTP_PASSWORD": None})
    unavailable = post(app2, valid_form(clock2), accept_json=False)
    assert unavailable.status == 503
    assert 'href="/lead.html"' in unavailable.text
    assert "mailto:" in unavailable.text


@pytest.mark.parametrize("method", ["GET", "HEAD", "PUT", "DELETE", "OPTIONS"])
def test_non_post_405(method: str, app_dir: Path) -> None:
    app, sender, _ = make_app(app_dir)
    resp = call(app, environ(method=method))
    assert resp.status == 405
    assert resp.headers["Allow"] == "POST"
    assert resp.json["ok"] is False
    assert sender.calls == 0


def test_body_over_cap_rejected(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    form = valid_form(clock, message="x" * 20000)
    body = urlencode(form).encode()
    assert len(body) > 16384
    resp = call(app, environ(body=body))
    assert resp.status == 413
    assert resp.json["ok"] is False
    assert resp.json["error"] == "invalid"
    assert sender.calls == 0
    assert meta_lines(app_dir)[-1]["reason"] == "body_too_large"


def test_body_cap_from_config_override(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir, env_overrides={"LEAD_MAX_BODY_BYTES": "64"})
    resp = post(app, valid_form(clock))
    assert resp.status == 413
    assert sender.calls == 0


def test_wrong_content_type_rejected(app_dir: Path) -> None:
    app, sender, clock = make_app(app_dir)
    resp = post(app, valid_form(clock), content_type="multipart/form-data; boundary=x")
    assert resp.status == 400
    assert resp.json["error"] == "invalid"
    assert sender.calls == 0


def test_wsgi_callable(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    seen: list[str] = []

    def start_response(status: str, headers: list[tuple[str, str]]) -> None:
        seen.append(status)

    body = b"".join(app(environ(valid_form(clock)), start_response))
    assert seen == ["200 OK"]
    assert b'"ok": true' in body


def test_spam_answer_indistinguishable_from_success(app_dir: Path) -> None:
    app, _, clock = make_app(app_dir)
    real = post(app, valid_form(clock))
    spam = post(app, valid_form(clock, website="x"))
    assert real.status == spam.status == 200
    assert set(real.json) == set(spam.json)
