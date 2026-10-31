"""FastAPI app — S0 surface: GET /health only."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.logging_setup import setup_logging
from core.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Собрать приложение; CORS и уровень логов — из профиля режима (`APP_ENV`)."""
    cfg = settings or get_settings()
    setup_logging(cfg.log_level)

    application = FastAPI(title="portfolio_sell", version="0.1.0")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @application.get("/health")
    def health() -> dict[str, str]:
        """Liveness JSON — no secrets, no dependency probes."""
        return {"status": "ok"}

    return application


app = create_app()
