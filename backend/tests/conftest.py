import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client():
    settings = Settings(_env_file=None, database_url="postgresql+asyncpg://test:test@localhost/test")
    with TestClient(create_app(settings)) as client:
        yield client
