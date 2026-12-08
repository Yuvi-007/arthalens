"""Real Postgres on port 5434. Every run migrates its own throwaway database."""

import asyncio
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from retailedge_api.config import Settings

ROOT = Path(__file__).resolve().parents[2]


class Db:
    def __init__(self, name, settings):
        self.name, self.s = name, settings

    def _password(self, user):
        return {
            "retailedge_owner": self.s.retailedge_owner_password,
            "retailedge_app": self.s.retailedge_app_password,
            "retailedge_ingest": self.s.retailedge_ingest_password,
            "postgres": self.s.postgres_password,
        }[user].get_secret_value()

    @asynccontextmanager
    async def connect(self, user, tenant=None):
        conn = await asyncpg.connect(
            host=self.s.postgres_host,
            port=self.s.postgres_port,
            user=user,
            password=self._password(user),
            database=self.name,
        )
        try:
            if tenant is not None:
                await conn.execute("SELECT set_config('app.tenant_id', $1, false)", str(tenant))
            yield conn
        finally:
            await conn.close()

    def app(self, tenant=None):
        return self.connect("retailedge_app", tenant)

    def ingest(self):
        return self.connect("retailedge_ingest")

    @asynccontextmanager
    async def app_with_context(self):
        """Like a pool acquire: the caller sets app.tenant_id itself, per transaction."""
        async with self.connect("retailedge_app") as conn:
            yield conn

    def owner(self):
        return self.connect("retailedge_owner")

    def superuser(self):
        return self.connect("postgres")

    def alembic(self):
        cfg = Config(str(ROOT / "alembic.ini"))
        cfg.attributes["url"] = self.s.owner_database_url(self.name)
        return cfg


async def admin(settings, *statements):
    async with Db("postgres", settings).superuser() as conn:
        for sql in statements:
            await conn.execute(sql)


async def create_database(template="template1"):
    db = Db(f"test_{uuid.uuid4().hex}", Settings())
    await admin(
        db.s,
        f"CREATE DATABASE {db.name} OWNER retailedge_owner TEMPLATE {template}",
        f"REVOKE ALL ON DATABASE {db.name} FROM PUBLIC",
        # Clones do not copy database ACLs, so mirror infra/postgres/init.sh here.
        f"GRANT CONNECT ON DATABASE {db.name} TO retailedge_app, retailedge_ingest",
    )
    return db


async def drop_database(db):
    await admin(db.s, f"DROP DATABASE {db.name} WITH (FORCE)")


@asynccontextmanager
async def scratch_database(template="template1"):
    db = await create_database(template)
    try:
        yield db
    finally:
        await drop_database(db)


@pytest.fixture
async def empty_db():
    async with scratch_database() as db:
        yield db


@pytest.fixture(scope="session")
def template():
    """Migrate once per run; each test then clones this database."""
    database = asyncio.run(create_database())
    try:
        command.upgrade(database.alembic(), "head")
        yield database.name
    finally:
        asyncio.run(drop_database(database))


@pytest.fixture
async def db(template):
    async with scratch_database(template) as database:
        yield database
