"""api.client_ip.resolve_client_ip: direct / trusted_proxy / spoofing / unknown (guard.md)."""

from __future__ import annotations

from starlette.requests import Request

from api.client_ip import UNKNOWN, resolve_client_ip
from core.settings import IpConfig


def _request(peer: str | None, xff: list[str] | None = None,
             header: str = "x-forwarded-for") -> Request:
    headers = [(header.encode(), v.encode()) for v in (xff or [])]
    scope = {
        "type": "http", "method": "POST", "path": "/chat", "headers": headers,
        "client": (peer, 50000) if peer is not None else None,
    }
    return Request(scope)


TRUSTED = IpConfig(source="trusted_proxy", trusted_proxies=["10.0.0.0/8", "fd00::/8"])


def test_direct_uses_peer() -> None:
    assert resolve_client_ip(_request("203.0.113.7"), IpConfig()) == "203.0.113.7"


def test_direct_ignores_xff() -> None:
    req = _request("203.0.113.7", ["198.51.100.1"])
    assert resolve_client_ip(req, IpConfig()) == "203.0.113.7"


def test_direct_ipv6_normalised() -> None:
    assert resolve_client_ip(_request("2001:DB8:0:0::1"), IpConfig()) == "2001:db8::1"


def test_trusted_peer_takes_rightmost_untrusted() -> None:
    req = _request("10.0.0.5", ["198.51.100.1, 203.0.113.9, 10.0.0.7"])
    assert resolve_client_ip(req, TRUSTED) == "203.0.113.9"


def test_trusted_peer_multiple_headers() -> None:
    req = _request("10.0.0.5", ["198.51.100.1", "203.0.113.9"])
    assert resolve_client_ip(req, TRUSTED) == "203.0.113.9"


def test_trusted_ipv6_proxy() -> None:
    req = _request("fd00::1", ["2001:db8::99"])
    assert resolve_client_ip(req, TRUSTED) == "2001:db8::99"


def test_untrusted_peer_with_spoofed_xff_uses_peer() -> None:
    req = _request("203.0.113.50", ["1.2.3.4"])
    assert resolve_client_ip(req, TRUSTED) == "203.0.113.50"


def test_trusted_peer_without_header_uses_peer() -> None:
    assert resolve_client_ip(_request("10.0.0.5"), TRUSTED) == "10.0.0.5"


def test_trusted_peer_all_hops_trusted_uses_peer() -> None:
    assert resolve_client_ip(_request("10.0.0.5", ["10.1.1.1"]), TRUSTED) == "10.0.0.5"


def test_garbage_hop_is_unknown() -> None:
    req = _request("10.0.0.5", ["not-an-ip"])
    assert resolve_client_ip(req, TRUSTED) == UNKNOWN


def test_missing_client_is_unknown() -> None:
    assert resolve_client_ip(_request(None), IpConfig()) == UNKNOWN


def test_unparsable_peer_is_unknown() -> None:
    assert resolve_client_ip(_request("testclient"), IpConfig()) == UNKNOWN
    assert resolve_client_ip(_request(""), TRUSTED) == UNKNOWN
