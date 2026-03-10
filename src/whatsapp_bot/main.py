from __future__ import annotations

from fastapi import FastAPI

from .api.routes import router
from .config import load_settings
from .utils.logging import configure_logging


def create_app() -> FastAPI:
    settings = load_settings()
    configure_logging(settings)

    app = FastAPI(
        title="WhatsApp Txt2Book",
        version="0.1.0",
        description="Multi-tenant WhatsApp booking automation platform",
    )

    app.include_router(router, prefix="/api")

    return app


app = create_app()


__all__ = ["app", "create_app"]
