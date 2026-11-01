"""Определение клиентского IP для дневных лимитов (guard.md §Client IP source).

IP используется только как ключ в памяти лимитера; нигде не логируется и не пишется на диск.
"""

from __future__ import annotations

import ipaddress

from starlette.requests import Request

from core.settings import IpConfig

UNKNOWN = "unknown"

IpNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


def _parse(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def _trusted(ip: str, networks: list[IpNetwork]) -> bool:
    addr = ipaddress.ip_address(ip)
    return any(addr in net for net in networks)


def resolve_client_ip(request: Request, ip_cfg: IpConfig) -> str:
    """`direct` — адрес пира; `trusted_proxy` — правый недоверенный адрес из заголовка прокси."""
    peer = _parse(request.client.host if request.client else None)
    if peer is None:
        return UNKNOWN
    if ip_cfg.source != "trusted_proxy":
        return peer
    networks = [ipaddress.ip_network(n, strict=False) for n in ip_cfg.trusted_proxies]
    if not _trusted(peer, networks):
        return peer
    values = request.headers.getlist(ip_cfg.proxy_header)
    hops = [h.strip() for value in values for h in value.split(",") if h.strip()]
    for hop in reversed(hops):
        addr = _parse(hop)
        if addr is None:
            return UNKNOWN
        if not _trusted(addr, networks):
            return addr
    return peer
