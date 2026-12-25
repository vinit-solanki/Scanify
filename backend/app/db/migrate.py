"""Run Alembic migrations programmatically (on startup, so free-tier deploys need no shell)."""

from __future__ import annotations

import logging

import anyio
from alembic import command
from alembic.config import Config

from app.core.config import BASE_DIR, get_settings

logger = logging.getLogger(__name__)


def alembic_config() -> Config:
    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
    cfg.attributes["configure_logger"] = False
    return cfg


def _upgrade() -> None:
    command.upgrade(alembic_config(), "head")


async def run_migrations() -> None:
    await anyio.to_thread.run_sync(_upgrade)
    logger.info("Database migrations are up to date")
