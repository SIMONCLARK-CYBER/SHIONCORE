
import logging

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import settings
from database.models import Base


logger = logging.getLogger("SHION_CORE.database")


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db():
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        logger.info("Database initialized successfully.")

    except Exception:
        logger.exception("Database initialization failed.")
        raise


async def close_db():
    try:
        await engine.dispose()
        logger.info("Database connections closed.")

    except Exception:
        logger.exception("Database shutdown failed.")
        raise
