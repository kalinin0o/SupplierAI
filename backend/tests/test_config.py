import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_environment_loading(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")
    monkeypatch.setenv("CORS_ORIGINS", '["https://supplier.example"]')
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    settings = Settings(_env_file=None)
    assert settings.database_url.hosts()[0]["host"] == "localhost"
    assert settings.cors_origins == ["https://supplier.example"]
    assert settings.log_level == "WARNING"
    assert "test:test" not in repr(settings)


@pytest.mark.parametrize("origin", ["*", "https://*.example", "https://example/path", "file://example"])
def test_cors_rejects_non_origins(origin):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql+asyncpg://test:test@localhost/test", cors_origins=[origin])


def test_rejects_sync_driver():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql://test:test@localhost/test")
