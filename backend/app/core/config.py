from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: PostgresDsn = Field(repr=False)
    cors_origins: list[str] = ["http://localhost:5173"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    two_gis_api_key: SecretStr = Field(default=SecretStr(""), validation_alias="TWO_GIS_API_KEY", repr=False)
    two_gis_timeout: float = Field(default=8, gt=0, le=8)
    supplier_result_limit: int = Field(default=20, ge=1, le=30)

    @field_validator("database_url")
    @classmethod
    def async_driver(cls, value: PostgresDsn) -> PostgresDsn:
        if value.scheme != "postgresql+asyncpg":
            raise ValueError("DATABASE_URL must use postgresql+asyncpg")
        return value

    @field_validator("cors_origins")
    @classmethod
    def explicit_origins(cls, values: list[str]) -> list[str]:
        from urllib.parse import urlsplit

        for value in values:
            parsed = urlsplit(value)
            if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                    or "*" in value or parsed.path or parsed.query or parsed.fragment
                    or parsed.username or parsed.password):
                raise ValueError("CORS origins must be explicit HTTP(S) origins without paths")
        return values


@lru_cache
def get_settings() -> Settings:
    return Settings()
