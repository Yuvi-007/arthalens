import asyncio

from alembic import context
from retailedge_api.config import Settings
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool


def run(connection: Connection) -> None:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


async def main() -> None:
    # -x db=NAME targets another database on the same server (used by pipeline tests).
    url = context.config.attributes.get("url") or Settings().owner_database_url(
        context.get_x_argument(as_dictionary=True).get("db")
    )
    engine = create_async_engine(url, poolclass=NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(run)
    await engine.dispose()


asyncio.run(main())
