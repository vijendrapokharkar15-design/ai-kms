"""Central settings, loaded from environment variables / the .env file."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_user: str = "kms"
    postgres_password: str = "change_me"
    postgres_db: str = "kms"
    postgres_host: str = "localhost"
    postgres_port: int = 5433

    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    app_env: str = "dev"

    # Optional full connection string, e.g. a hosted Postgres such as Neon:
    #   postgresql://user:password@host/dbname?sslmode=require
    # When set, it overrides the POSTGRES_* settings above. Leave it unset for local Docker.
    database_url_override: str | None = Field(default=None, validation_alias="DATABASE_URL")

    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return normalise_database_url(self.database_url_override)
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


def normalise_database_url(url: str) -> str:
    """Hosted providers give 'postgres://' or 'postgresql://'; SQLAlchemy needs the psycopg driver named."""
    url = url.strip()
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
