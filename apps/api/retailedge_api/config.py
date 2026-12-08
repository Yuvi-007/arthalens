from pathlib import Path
from typing import Literal, Self

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env", extra="ignore"
    )

    # "dev" enables the local sign-in token endpoint. Anything else (the default) disables it.
    app_env: Literal["dev", "production"] = "production"
    api_host: str = "127.0.0.1"
    api_port: int = 8001

    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker_model: str = "BAAI/bge-reranker-base"

    langfuse_public_key: str = ""
    langfuse_secret_key: SecretStr = SecretStr("")
    langfuse_host: str = "https://cloud.langfuse.com"

    # Empty endpoint means real AWS S3; a URL selects a local S3-compatible server.
    s3_endpoint_url: str = ""
    s3_bucket: str = "retailedge-bronze"
    aws_region: str = "ap-south-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: SecretStr = SecretStr("")

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5434
    postgres_db: str = "retailedge"
    postgres_password: SecretStr = SecretStr("")  # superuser: tests only
    retailedge_owner_password: SecretStr = SecretStr("")  # migrations only
    retailedge_app_password: SecretStr = SecretStr("")  # the API's role
    retailedge_ingest_password: SecretStr = SecretStr("")  # pipelines: public data only

    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_api_key: SecretStr = SecretStr("")
    qdrant_collection: str = "filings_v1"
    reranker_url: str = "http://127.0.0.1:8002"
    redis_host: str = "127.0.0.1"
    redis_port: int = 6379
    redis_password: SecretStr = SecretStr("")
    # Per (tenant, user) request limits (security finding M1)
    rate_limit_ask_per_minute: int = 20
    rate_limit_search_per_minute: int = 60
    rate_limit_matrix_per_hour: int = 10
    # Base URL of the web app, used for citation links inside Excel exports
    app_base_url: str = "http://localhost:5173"
    # NSE EQUITY_L.csv, used to recognise listed companies we have not indexed
    listed_companies_csv: Path = (
        Path(__file__).resolve().parents[3] / "data" / "reference" / "EQUITY_L.csv"
    )

    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"  # verified free-tier on 2026-12-02

    # HS256 signing key for API tokens; tenant_id comes only from a verified token.
    jwt_secret: SecretStr = SecretStr("")

    @field_validator("langfuse_public_key", "aws_access_key_id", "s3_endpoint_url")
    @classmethod
    def strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("langfuse_secret_key", "aws_secret_access_key")
    @classmethod
    def strip_secret(cls, value: SecretStr) -> SecretStr:
        return SecretStr(value.get_secret_value().strip())

    @model_validator(mode="after")
    def aws_keys_come_in_pairs(self) -> Self:
        if bool(self.aws_access_key_id) != bool(self.aws_secret_access_key):
            raise ValueError("Set both AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY, or neither")
        return self

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    def _database_url(self, user: str, password: SecretStr, name: str | None) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=user,
            password=password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=name or self.postgres_db,
        )

    def owner_database_url(self, name: str | None = None) -> URL:
        return self._database_url("retailedge_owner", self.retailedge_owner_password, name)

    def app_database_url(self, name: str | None = None) -> URL:
        return self._database_url("retailedge_app", self.retailedge_app_password, name)

    def ingest_database_url(self, name: str | None = None) -> URL:
        return self._database_url("retailedge_ingest", self.retailedge_ingest_password, name)

    def redis_url(self) -> str:
        from urllib.parse import quote

        password = quote(self.redis_password.get_secret_value(), safe="")
        return f"redis://:{password}@{self.redis_host}:{self.redis_port}/0"
