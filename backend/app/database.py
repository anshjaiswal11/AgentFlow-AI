"""
Async SQLAlchemy database engine and session management.
Supports PostgreSQL (with pgvector for production) and SQLite/aiosqlite (for local dev/testing).
Provides Base declarative model, async session factory, and FastAPI dependency.
"""
from __future__ import annotations

import logging
from typing import AsyncGenerator

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

logger = logging.getLogger(__name__)

# Normalize DATABASE_URL for async
db_url = settings.DATABASE_URL
if db_url.startswith("sqlite://"):
    db_url = db_url.replace("sqlite://", "sqlite+aiosqlite://", 1)

engine_kwargs = {"echo": settings.DB_ECHO}
if "sqlite" in db_url:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs.update({
        "pool_size": settings.DB_POOL_SIZE,
        "max_overflow": settings.DB_MAX_OVERFLOW,
        "pool_timeout": settings.DB_POOL_TIMEOUT,
        "pool_pre_ping": True,
    })

engine = create_async_engine(db_url, **engine_kwargs)

if "sqlite" in db_url:
    @event.listens_for(engine.sync_engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields an async DB session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """
    Create all tables and ensure pgvector extension is available.
    """
    # Import all models to register with Base.metadata
    import app.auth.models  # noqa: F401
    import app.agents.models  # noqa: F401
    import app.execution.models  # noqa: F401
    import app.memory.models  # noqa: F401
    import app.rag.models  # noqa: F401
    import app.approval.models  # noqa: F401

    async with engine.begin() as conn:
        if "postgres" in db_url:
            try:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            except Exception as exc:
                logger.warning("Could not enable pgvector extension: %s", exc)
        await conn.run_sync(Base.metadata.create_all)
        logger.info("Database initialized successfully at %s", db_url)


async def close_db() -> None:
    """Dispose the engine connection pool on shutdown."""
    await engine.dispose()
