"""Exercise real PostgreSQL policy behavior, not SQLite emulation."""
import os
import uuid

import pytest
from sqlalchemy import text

from backend.app.database.connection import build_engine
from backend.app.models.auth import User


@pytest.mark.security
@pytest.mark.skipif(os.getenv("RUN_POSTGRES_RLS_TEST") != "1", reason="Requires disposable migrated PostgreSQL")
async def test_postgres_reader_has_only_own_rows():
    engine = build_engine()
    owner, other = uuid.uuid4(), uuid.uuid4()
    try:
        from sqlalchemy.ext.asyncio import async_sessionmaker
        maker = async_sessionmaker(engine, expire_on_commit=False)
        async with maker() as db:
            for uid in (owner, other):
                db.add(User(id=uid, username=uid.hex, username_normalized=uid.hex,
                            email_encrypted="test", email_blind_index=uid.hex,
                            full_name_encrypted="test", status="active"))
            await db.flush()
            await db.execute(text("SELECT set_config('piggy.user_id', :uid, true)"), {"uid": str(owner)})
            await db.execute(text("SET LOCAL ROLE piggy_vault_reader"))
            rows = (await db.execute(text("SELECT id FROM users"))).scalars().all()
            assert rows == [owner]
            await db.execute(text("SELECT set_config('piggy.user_id', '', true)"))
            assert (await db.execute(text("SELECT id FROM users"))).all() == []
            await db.rollback()
    finally:
        await engine.dispose()
