import os

import pytest
from sqlalchemy import text

from app.core.config import Settings
from app.db.session import create_database


@pytest.mark.asyncio
async def test_postgres_connection():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a dedicated PostgreSQL test database")
    engine, factory = create_database(Settings(_env_file=None, database_url=url))
    try:
        async with factory() as session:
            assert (await session.execute(text("SELECT 1"))).scalar_one() == 1
    finally:
        await engine.dispose()
