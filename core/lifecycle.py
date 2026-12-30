
import logging

from aiogram import Bot

from sqlalchemy import text

from database.database import SessionLocal
from core.redis_manager import connect_redis, close_redis
from core.workflow_scheduler import start_scheduler, stop_scheduler


logger = logging.getLogger("SHION_CORE.lifecycle")

_started = False
_bot: Bot | None = None


async def startup(bot: Bot):
    global _started, _bot

    if _started:
        logger.warning("Lifecycle already started")
        return

    logger.info("Starting SHION CORE infrastructure")

    # 1. PostgreSQL
    async with SessionLocal() as session:
        await session.execute(text("SELECT 1"))

    logger.info("PostgreSQL ready")

    # 2. Redis
    await connect_redis()
    logger.info("Redis ready")

    # 3. Workflow Scheduler
    _bot = bot

    try:
        await start_scheduler(_bot)
    except Exception:
        await close_redis()
        _bot = None
        logger.exception("Scheduler startup failed")
        raise

    _started = True
    logger.info("SHION CORE infrastructure ready")


async def shutdown():
    global _started, _bot

    logger.info("Stopping SHION CORE infrastructure")

    try:
        await stop_scheduler()
    except Exception:
        logger.exception("Scheduler shutdown failed")

    try:
        await close_redis()
    except Exception:
        logger.exception("Redis shutdown failed")

    _bot = None
    _started = False

    logger.info("SHION CORE infrastructure stopped")


def register_lifecycle(dispatcher):
    dispatcher.startup.register(startup)
    dispatcher.shutdown.register(shutdown)

    logger.info("Lifecycle hooks registered")
