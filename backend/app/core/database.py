"""Async PostgreSQL connection management and health probe."""

import asyncio
import time
from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings
from app.schemas.health import DependencyStatus

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine(settings: Settings | None = None) -> AsyncEngine:
    """Lazily create and return the shared async SQLAlchemy engine."""
    global _engine, _session_factory
    if _engine is None:
        cfg = settings or get_settings()
        _engine = create_async_engine(
            cfg.database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            echo=cfg.debug,
        )
        _session_factory = async_sessionmaker(
            bind=_engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _engine


def get_session_factory(settings: Settings | None = None) -> async_sessionmaker[AsyncSession]:
    """Return the shared async session maker."""
    if _session_factory is None:
        get_engine(settings)
    assert _session_factory is not None
    return _session_factory


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding an async database session."""
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def dispose_engine() -> None:
    """Close pooled database connections on shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None


async def check_postgres(
    settings: Settings | None = None,
    timeout_seconds: float | None = None,
) -> DependencyStatus:
    """Verify PostgreSQL connectivity using a lightweight SELECT 1 query."""
    cfg = settings or get_settings()
    timeout = timeout_seconds if timeout_seconds is not None else cfg.healthcheck_timeout_seconds
    start = time.perf_counter()
    try:
        engine = get_engine(cfg)
        async with asyncio.timeout(timeout):
            async with engine.connect() as conn:
                result = await conn.execute(text("SELECT 1"))
                scalar = result.scalar_one()
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return DependencyStatus(
            name="postgres",
            status="healthy" if scalar == 1 else "unhealthy",
            latency_ms=latency_ms,
            details={"driver": "asyncpg"},
        )
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return DependencyStatus(
            name="postgres",
            status="unhealthy",
            latency_ms=latency_ms,
            error=f"{type(exc).__name__}: {exc}",
        )
