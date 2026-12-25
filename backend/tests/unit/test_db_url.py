import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings
from app.db.session import postgres_connect_args


@pytest.mark.parametrize(
    ("raw", "expected_prefix"),
    [
        ("postgres://u:p@host/db", "postgresql+asyncpg://"),
        ("postgresql://u:p@host/db", "postgresql+asyncpg://"),
        ("sqlite:///./x.db", "sqlite+aiosqlite://"),
    ],
)
def test_database_url_gets_async_driver(raw: str, expected_prefix: str) -> None:
    assert Settings(_env_file=None, database_url=raw).database_url.startswith(expected_prefix)


def test_neon_url_is_adapted_for_asyncpg() -> None:
    raw = "postgresql+asyncpg://u:p@ep-cool-1.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    url, args = postgres_connect_args(raw)
    assert "sslmode" not in url.query and "channel_binding" not in url.query
    assert args == {"ssl": "require"}
    create_async_engine(url, connect_args=args)  # must not raise


def test_pooled_endpoints_disable_prepared_statement_cache() -> None:
    for raw in (
        "postgresql+asyncpg://u:p@ep-cool-1-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require",
        "postgresql+asyncpg://u:p@aws-0-eu-west-1.pooler.supabase.com:6543/postgres",
    ):
        _, args = postgres_connect_args(raw)
        assert args["statement_cache_size"] == 0
        assert args["prepared_statement_cache_size"] == 0
        assert args["prepared_statement_name_func"]() != args["prepared_statement_name_func"]()


def test_plain_url_needs_no_connect_args() -> None:
    _, args = postgres_connect_args("postgresql+asyncpg://u:p@localhost:5432/scanify")
    assert args == {}
