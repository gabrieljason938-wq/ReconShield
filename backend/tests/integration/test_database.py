import pytest
from sqlalchemy import text
from backend.app.db.session import async_engine, AsyncSessionLocal


@pytest.mark.asyncio
async def test_database_connection_and_query():
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("SELECT 1 AS alive"))
        row = result.fetchone()
        assert row is not None
        assert row[0] == 1


@pytest.mark.asyncio
async def test_database_dialect_inspection():
    assert async_engine.dialect.name in ("sqlite", "postgresql")
