"""Обработчик формы заявки для RU-хостинга (sweb): только stdlib, без импортов из `src/`.

Каталог приложения (app dir) — родитель пакета: `deploy/sweb/` локально, `lead_app/` на хостинге.
"""

from __future__ import annotations

from pathlib import Path

DEFAULT_APP_DIR = Path(__file__).resolve().parent.parent

__all__ = ["DEFAULT_APP_DIR"]
