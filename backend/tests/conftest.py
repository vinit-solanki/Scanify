"""Shared fixtures.

Every test gets its own SQLite database (a copy of a template migrated once per session,
so the Alembic migrations themselves are exercised) and a fresh app instance.

Set TEST_DATABASE_URL to an empty Postgres database to run the same suite against Postgres
(production's database): migrations run down and up once, and tables are truncated per test.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="scanify-tests-"))
_TEMPLATE = _TMP / "template.db"
_PG_URL = os.environ.get("TEST_DATABASE_URL", "")

os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DATABASE_URL": _PG_URL or f"sqlite+aiosqlite:///{_TEMPLATE.as_posix()}",
        "AUTO_MIGRATE": "false",
        "LLM_API_KEY": "",
        "STRIPE_SECRET_KEY": "",
        "SMTP_HOST": "",
        "LOG_LEVEL": "WARNING",
    }
)

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.integrations import ocr  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"

BISCUIT_LABEL = """Nutritional Information (Approx.) Per 100g Per serve (30g)
Energy 512 kcal 154 kcal
Protein 6.2g 1.9g
Carbohydrate 64.0g 19.2g
of which Total Sugars 28.0g 8.4g
Total Fat 25.0g 7.5g
Saturated Fat 12.0g 3.6g
Trans Fat 0.1g 0.03g
Cholesterol 5mg 1.5mg
Sodium 350mg 105mg
INGREDIENTS: Refined Wheat Flour (Maida), Sugar, Palm Oil, Cocoa Solids (4%), Invert Sugar Syrup,
Raising Agents [503(ii), 500(ii)], Salt, Emulsifier (322), Artificial Flavouring Substances (Vanilla).
Contains Wheat, Soy."""

OATS_LABEL = """Nutrition information per 100g
Energy 1600kJ / 379kcal
Fat 6.5g
of which saturates 1.2g
Carbohydrate 67.7g
of which sugars 1.0g
Fibre 10.1g
Protein 13.2g
Salt 0.01g
Ingredients: Rolled oats (100%)."""


def ocr_ready() -> bool:
    return ocr.ocr_available()


requires_tesseract = pytest.mark.skipif(not ocr_ready(), reason="Tesseract is not installed")


@pytest.fixture(scope="session", autouse=True)
def _migrated_template() -> Iterator[None]:
    from alembic import command

    from app.db.migrate import alembic_config

    get_settings.cache_clear()
    if _PG_URL:
        command.downgrade(alembic_config(), "base")  # exercise downgrades too
    command.upgrade(alembic_config(), "head")
    yield
    shutil.rmtree(_TMP, ignore_errors=True)


@pytest.fixture
def settings_override(monkeypatch: pytest.MonkeyPatch):
    """Change settings for one test: ``settings_override(FREE_MONTHLY_SCANS="2")``."""

    def apply(**env: str) -> None:
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        get_settings.cache_clear()

    yield apply
    get_settings.cache_clear()


@pytest.fixture
async def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[httpx.AsyncClient]:
    if _PG_URL:
        await _truncate_postgres()
    else:
        db_file = tmp_path / "scanify.db"
        shutil.copy(_TEMPLATE, db_file)
        monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()
    limiter.__init__()  # fresh buckets and a lock bound to this test's event loop
    ocr._limiter = None

    from app.main import create_app

    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:
        yield http
    await db_session.dispose_engine()
    get_settings.cache_clear()


async def _truncate_postgres() -> None:
    from sqlalchemy import text

    import app.models  # noqa: F401  (register tables)
    from app.db.base import Base

    get_settings.cache_clear()
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with db_session.get_engine().begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    await db_session.dispose_engine()


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, str]]:
    """Capture emails instead of sending (or logging) them."""
    sent: list[dict[str, str]] = []

    async def fake_send(to: str, subject: str, text: str) -> None:
        sent.append({"to": to, "subject": subject, "text": text})

    monkeypatch.setattr("app.integrations.email.send_email", fake_send)
    return sent


async def register(
    http: httpx.AsyncClient, email: str = "ada@example.com", password: str = "correct-horse-9", name: str = "Ada"
) -> dict[str, str]:
    res = await http.post("/api/v1/auth/register", json={"email": email, "password": password, "full_name": name})
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}
