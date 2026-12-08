"""
Purpose: This file will manage database connectivity throughout the application.

It will provide:
- An asynchronous SQLAlchemy engine.
- An asynchronous session factory.
- A reusable database session dependency for FastAPI.
- Proper session cleanup after each request.

"""


from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings


# Create the asynchronous database engine.
engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_pre_ping=True,
)


# Create a reusable factory for asynchronous database sessions.
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Provide an asynchronous database session.

    FastAPI endpoints can use this function through Depends().
    The session is automatically closed after the request finishes.
    """

    async with AsyncSessionLocal() as session:
        yield session


async def close_database_connection() -> None:
    """Dispose of the database connection pool during application shutdown."""

    await engine.dispose()


"""
Important design points:
- pool_pre_ping=True checks pooled connections before using them.
- expire_on_commit=False keeps ORM object attributes accessible after commits.
- get_db() provides a separate session for each request.
- close_database_connection() disposes of the engine during application shutdown.

"""

