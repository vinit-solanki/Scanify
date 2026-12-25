from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

from sqlalchemy import URL, event, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def postgres_connect_args(url: str) -> tuple[URL, dict[str, Any]]:
    """Adapt a hosted-Postgres URL (Neon, Supabase, Render) for asyncpg.

    Providers hand out libpq URLs with ``sslmode``/``channel_binding`` query params, which
    asyncpg rejects as unknown keyword arguments; it takes the same modes via ``ssl``.
    Pooled endpoints (Neon ``-pooler`` hosts, Supabase port 6543) run PgBouncer in
    transaction mode, which can't keep server-side prepared statements between
    transactions, so statement caching is turned off and names are made unique.
    """
    parsed = make_url(url)
    query = dict(parsed.query)
    args: dict[str, Any] = {}
    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)
    if sslmode and "ssl" not in query:
        args["ssl"] = sslmode if isinstance(sslmode, str) else sslmode[0]
    if "pooler" in (parsed.host or "") or parsed.port == 6543:
        args["statement_cache_size"] = 0
        args["prepared_statement_cache_size"] = 0
        args["prepared_statement_name_func"] = lambda: f"__asyncpg_{uuid4()}__"
    return parsed.set(query=query), args


def _build_engine(url: str, echo: bool) -> AsyncEngine:
    if url.startswith("sqlite"):
        engine = create_async_engine(url, echo=echo, connect_args={"check_same_thread": False})

        @event.listens_for(engine.sync_engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # type: ignore[no-untyped-def]
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()

        return engine
    pg_url, connect_args = postgres_connect_args(url)
    # Small pool: free Postgres tiers cap connections (Neon/Supabase ~20-60).
    return create_async_engine(
        pg_url,
        echo=echo,
        connect_args=connect_args,
        pool_size=5,
        max_overflow=5,
        pool_pre_ping=True,
        pool_recycle=300,
    )


def get_engine() -> AsyncEngine:
    global _engine, _sessionmaker
    if _engine is None:
        settings = get_settings()
        _engine = _build_engine(settings.database_url, settings.db_echo)
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    get_engine()
    assert _sessionmaker is not None
    return _sessionmaker


async def get_db() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def dispose_engine() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _sessionmaker = None
