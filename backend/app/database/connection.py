"""Async PostgreSQL engine and connection pooling."""
from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.config import settings


def _prepare_asyncpg_url_and_connect_args(url: str) -> tuple[str, dict]:
    """Strip libpq-only query params (sslmode, channel_binding) for asyncpg."""
    parsed = urlsplit(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    connect_args: dict = {"timeout": settings.DATABASE_CONNECT_TIMEOUT, "command_timeout": settings.DATABASE_COMMAND_TIMEOUT}

    if "-pooler." in parsed.netloc or ".pooler." in parsed.netloc or parsed.port == 6543:
        connect_args["statement_cache_size"] = 0
        connect_args["prepared_statement_cache_size"] = 0
        connect_args["prepared_statement_name_func"] = lambda: f"__asyncpg_{uuid4()}__"

    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)

    if sslmode and "ssl" not in query:
        connect_args["ssl"] = sslmode
    elif not sslmode and "ssl" not in query and settings.DATABASE_SSL_MODE in {
        "require",
        "verify-ca",
        "verify-full",
    }:
        connect_args["ssl"] = settings.DATABASE_SSL_MODE

    cleaned_url = urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment)
    )
    return cleaned_url, connect_args


def build_engine(database_url: str | None = None) -> AsyncEngine:
    url = database_url or settings.DATABASE_URL
    kwargs: dict = {
        "echo": settings.APP_DEBUG,
        "pool_pre_ping": settings.DATABASE_POOL_PRE_PING,
    }
    if url.startswith("postgresql+asyncpg"):
        url, connect_args = _prepare_asyncpg_url_and_connect_args(url)
        if connect_args:
            kwargs["connect_args"] = connect_args
    if url.startswith("postgresql"):
        kwargs.update(
            {
                "pool_size": settings.DATABASE_POOL_SIZE,
                "max_overflow": settings.DATABASE_MAX_OVERFLOW,
                "pool_timeout": settings.DATABASE_POOL_TIMEOUT,
                "pool_recycle": settings.DATABASE_POOL_RECYCLE,
                "pool_use_lifo": True,
            }
        )
    return create_async_engine(url, **kwargs)


engine: AsyncEngine = build_engine()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)
