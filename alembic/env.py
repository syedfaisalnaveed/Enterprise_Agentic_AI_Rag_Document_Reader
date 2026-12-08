
"""
Purpose of this file: env.py is the bridge between Alembic, our SQLAlchemy models, and PostgreSQL. 
It controls how migrations connect to the database and discover model changes.


Alembic migration environment.

Connects Alembic to the application's asynchronous PostgreSQL
database and registers all SQLAlchemy ORM models for autogeneration.
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.database.base import Base
import app.models  # noqa: F401


# Alembic configuration object.
config = context.config


# Configure logging using alembic.ini.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Register all SQLAlchemy models.
# Importing app.models loads all seven model modules.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """
    Run migrations without creating a database connection.

    Alembic generates SQL statements using the configured
    database URL and SQLAlchemy model metadata.
    """

    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """
    Configure and execute migrations using a synchronous
    connection supplied by the asynchronous engine.
    """

    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """
    Run migrations using SQLAlchemy's asynchronous engine.

    The application uses asyncpg, so Alembic must use an
    asynchronous database connection.
    """

    connectable = create_async_engine(
        settings.database_url,
        poolclass=pool.NullPool,
    )

    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)

    finally:
        await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
