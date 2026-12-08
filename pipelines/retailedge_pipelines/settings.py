from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class PipelineSettings(BaseSettings):
    """Reads the repo-root .env. Pipelines connect to Postgres only as retailedge_ingest."""

    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5434
    postgres_db: str = "retailedge"
    retailedge_ingest_password: SecretStr = SecretStr("")

    s3_endpoint_url: str = ""
    s3_bucket: str = "retailedge-bronze"
    aws_region: str = "ap-south-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: SecretStr = SecretStr("")

    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_api_key: SecretStr = SecretStr("")
    qdrant_collection: str = "filings_v1"

    def ingest_dsn(self, database: str | None = None) -> str:
        from psycopg.conninfo import make_conninfo

        return make_conninfo(
            host=self.postgres_host,
            port=self.postgres_port,
            dbname=database or self.postgres_db,
            user="retailedge_ingest",
            password=self.retailedge_ingest_password.get_secret_value(),
        )
