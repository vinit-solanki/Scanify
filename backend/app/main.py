"""Scanify API application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app import __version__
from app.api.routes import auth, billing, public, scans, users
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.db.migrate import run_migrations
from app.db.session import dispose_engine
from app.integrations import llm, ocr

logger = logging.getLogger("scanify")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if settings.auto_migrate:
        await run_migrations()
    ocr.ocr_available()  # probe once at boot and log the result
    if settings.is_production and settings.database_url.startswith("sqlite"):
        logger.warning(
            "Running on SQLite in production: free hosts wipe the disk on every deploy/restart. "
            "Set DATABASE_URL to a free Postgres (Neon/Supabase) to keep user data."
        )
    logger.info(
        "Scanify API %s started (env=%s, ai=%s, billing=%s)",
        __version__,
        settings.environment,
        settings.llm_enabled,
        settings.stripe_enabled,
    )
    yield
    await llm.close_client()
    await dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.json_logs)
    app = FastAPI(
        title="Scanify API",
        version=__version__,
        description="Food-label OCR, nutrition intelligence and personalised health scoring.",
        lifespan=lifespan,
        docs_url=f"{settings.api_prefix}/docs",
        redoc_url=None,
        openapi_url=f"{settings.api_prefix}/openapi.json",
    )
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Retry-After"],
        max_age=600,
    )
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    api = APIRouter(prefix=settings.api_prefix)
    for module in (public, auth, users, scans, billing):
        api.include_router(module.router)
    app.include_router(api)

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {"service": "Scanify API", "version": __version__, "docs": f"{settings.api_prefix}/docs"}

    @app.get("/health", include_in_schema=False)
    async def liveness() -> dict[str, str]:
        # Cheap liveness probe for Render's health check and keep-warm pings.
        return {"status": "ok"}

    return app


app = create_app()
