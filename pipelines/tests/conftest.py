"""Integration fixtures: live SeaweedFS and a throwaway database migrated with the real Alembic
chain (run from the repo root, since migrations live with the API)."""

import shutil
import subprocess
import uuid

import psycopg
import pytest
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from retailedge_pipelines.settings import ROOT, PipelineSettings

SEED = ROOT / "data" / "seed"


class Admin(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    postgres_password: SecretStr = SecretStr("")


def admin(settings, sql):
    with psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname="postgres",
        user="postgres",
        password=Admin().postgres_password.get_secret_value(),
        autocommit=True,
    ) as conn:
        conn.execute(sql)


@pytest.fixture(scope="session")
def settings():
    s = PipelineSettings()
    assert s.s3_endpoint_url, "refusing to run integration tests against real AWS"
    return s


@pytest.fixture
def database(settings):
    name = f"test_{uuid.uuid4().hex}"
    admin(settings, f"CREATE DATABASE {name} OWNER retailedge_owner")
    try:
        admin(settings, f"REVOKE ALL ON DATABASE {name} FROM PUBLIC")
        uv = shutil.which("uv")
        assert uv, "uv is not on PATH"
        subprocess.run(  # noqa: S603 - fixed argv, no shell, generated database name
            [uv, "run", "alembic", "-x", f"db={name}", "upgrade", "head"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        yield name
    finally:
        admin(settings, f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture
def ingest(settings, database):
    with psycopg.connect(settings.ingest_dsn(database)) as conn:
        yield conn


@pytest.fixture
def s3(settings):
    from retailedge_pipelines.bronze import s3_client

    client = s3_client(settings)
    bucket = f"test-{uuid.uuid4().hex}"
    client.create_bucket(
        Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": settings.aws_region}
    )
    yield client, bucket
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            client.delete_object(Bucket=bucket, Key=item["Key"])
    client.delete_bucket(Bucket=bucket)


@pytest.fixture(scope="session")
def seed_pdf():
    path = SEED / "hdfcbank_sep2026_results.pdf"
    if not path.exists():
        pytest.skip("seed PDFs are not in the repo; put them in data/seed/")
    return path
