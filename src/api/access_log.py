"""Собственный access-лог: метод, шаблон маршрута, статус, длительность.

Без query, тела, заголовков и адреса клиента (D-025). Access-лог uvicorn выключен
(`--no-access-log`).
"""

from __future__ import annotations

import json
import time
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from core.logging_setup import get_logger

log = get_logger("api.access")


class AccessLogMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        t0 = time.perf_counter()
        status = {"code": 500}

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                status["code"] = int(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            route: Any = scope.get("route")
            record = {
                "method": scope.get("method", ""),
                "route": getattr(route, "path", None) or "unmatched",
                "status": status["code"],
                "duration_ms": int((time.perf_counter() - t0) * 1000),
            }
            log.info("access %s", json.dumps(record))
