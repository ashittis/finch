from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase

from config import settings

engine = create_async_engine(settings.DB_URL, echo=False, pool_pre_ping=True)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Apply incremental migrations for new columns
        await _apply_migrations(conn)


async def _apply_migrations(conn):
    """Add new columns to existing tables if they don't exist yet."""
    migrations = [
        # Phase 1: asset_type column for gold/bonds support
        "ALTER TABLE portfolio_asset ADD COLUMN asset_type VARCHAR(20) NOT NULL DEFAULT 'STOCK'",
    ]
    for sql in migrations:
        try:
            await conn.execute(__import__('sqlalchemy').text(sql))
        except Exception:
            pass  # Column already exists — safe to ignore
