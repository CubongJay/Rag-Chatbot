from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base

from app.config.settings import get_settings

Base = declarative_base()


@lru_cache
def get_database_engine() -> AsyncEngine:
    """Return the process-wide database engine (one connection pool)."""
    return create_async_engine(
        get_settings().database_url,
        echo=False,
        pool_pre_ping=True,
    )


@lru_cache
def get_async_database_session() -> async_sessionmaker[AsyncSession]:
    """Return the process-wide async session factory."""
    return async_sessionmaker(
        get_database_engine(), class_=AsyncSession, expire_on_commit=False
    )


def get_base():
    """Get the declarative base for models."""
    return Base
