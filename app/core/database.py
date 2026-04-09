"""
Async PostgreSQL database setup with SQLAlchemy 2.0.
"""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import text

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class Database:
    """Database connection manager."""

    def __init__(self):
        self.settings = get_settings()
        self.engine = None
        self.session_maker: async_sessionmaker[AsyncSession] | None = None

    async def initialize(self) -> None:
        """Initialize database engine and session maker."""
        self.engine = create_async_engine(
            self.settings.DATABASE_URL,
            echo=False,
            pool_size=self.settings.DATABASE_POOL_SIZE,
            max_overflow=self.settings.DATABASE_MAX_OVERFLOW,
            pool_timeout=self.settings.DATABASE_POOL_TIMEOUT,
            pool_recycle=self.settings.DATABASE_POOL_RECYCLE,
            pool_pre_ping=True,
        )

        self.session_maker = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

        # Ensure pgvector extension exists. Schema creation is handled by Alembic.
        try:
            async with self.engine.begin() as conn:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        except Exception:
            logger.exception("pgvector_extension_setup_failed")

    async def close(self) -> None:
        """Dispose database engine."""
        if self.engine:
            await self.engine.dispose()

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Yield an async session instance."""
        if self.session_maker is None:
            raise RuntimeError("Database not initialized")

        async with self.session_maker() as session:
            yield session


db = Database()


async def init_db() -> None:
    """Initialize database on startup."""
    await db.initialize()


async def close_db() -> None:
    """Close database resources on shutdown."""
    await db.close()
