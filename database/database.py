
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from sqlalchemy import text

from app.config import settings


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db():
    from database.models import Base

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

        await connection.execute(text("""
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS language_code VARCHAR(10)
            NOT NULL DEFAULT 'en'
        """))

        await connection.execute(text("""
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS language_source VARCHAR(10)
            NOT NULL DEFAULT 'auto'
        """))


async def close_db():
    await engine.dispose()


async def check_db():
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
        return True
