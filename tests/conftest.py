"""Test fixtures for PIGGY VAULT V2 (keeps production models 100% PostgreSQL while enabling isolated test runs)."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Ensure test environment variables before importing app
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("EMAIL_ENABLED", "false")


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "TEXT"


@compiles(UUID, "sqlite")
def _compile_uuid_sqlite(type_, compiler, **kw):
    return "CHAR(36)"


import backend.app.models  # noqa: F401
from backend.app.database.base import Base
from backend.app.database.session import get_db
from backend.app.integrations.redis.client import redis_manager
from backend.app.main import app
from backend.app.models.auth import Role
from backend.app.models.comms_audit import EventOutbox

_SQLITE_SEQ_COUNTER = 0


@event.listens_for(EventOutbox, "before_insert")
def _assign_sqlite_event_seq(mapper, connection, target):
    global _SQLITE_SEQ_COUNTER
    if connection.dialect.name == "sqlite" and target.sequence_no is None:
        _SQLITE_SEQ_COUNTER += 1
        target.sequence_no = _SQLITE_SEQ_COUNTER


@pytest_asyncio.fixture
async def session_factory(tmp_path):
    db_file = tmp_path / "test_harness.sqlite3"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    maker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as seed_sess:
        seed_sess.add(Role(name="investor", description="Investor role"))
        seed_sess.add(Role(name="admin", description="Admin role"))
        await seed_sess.commit()

    yield maker
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(session_factory) -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        try:
            yield db_session
            await db_session.commit()
        except Exception:
            await db_session.rollback()
            raise

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(autouse=True)
async def cleanup_redis_connections():
    yield
    await redis_manager.close()
