
import logging
from contextlib import suppress

from aiogram import Dispatcher
from redis.asyncio import Redis
from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal
from core.workflow_scheduler import start_scheduler, stop_scheduler


logger = logging.getLogger("SHION_CORE.lifecycle")

redis_client: Redis | None = None
_started = False


async def startup():
    global redis_client, _started

    if _started:
        logger.warning("Lifecycle is already started")
        return

    logger.info("Starting SHION CORE infrastructure")

    # 1. Database
    async with SessionLocal() as session:
        await session.execute(text("SELECT 1"))

    logger.info("PostgreSQL connection verified")

    # 2. Redis
    redis_client = Redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
        health_check_interval=30,
    )

    try:
        await redis_client.ping()
    except Exception:
        await redis_client.aclose()
        redis_client = None
        logger.exception("Redis connection failed")
        raise

    logger.info("Redis connection verified")

    # 3. Background scheduler
    try:
        await start_scheduler_from_lifecycle()
    except Exception:
        await redis_client.aclose()
        redis_client = None
        logger.exception("Scheduler startup failed")
        raise

    _started = True
    logger.info("SHION CORE infrastructure started")


async def start_scheduler_from_lifecycle():
    # The bot instance is supplied by the dispatcher startup hook.
    if _bot is None:
        raise RuntimeError("Telegram bot is not available")

    await start_scheduler(_bot)


_bot = None


async def shutdown():
    global redis_client, _started, _bot

    logger.info("Stopping SHION CORE infrastructure")

    with suppress(Exception):
        await stop_scheduler()

    if redis_client is not None:
        with suppress(Exception):
            await redis_client.aclose()
        redis_client = None

    _bot = None
    _started = False

    logger.info("SHION CORE infrastructure stopped")


def register_lifecycle(dispatcher: Dispatcher):
    global _bot

    _bot = dispatcher.bot

    dispatcher.startup.register(startup)
    dispatcher.shutdown.register(shutdown)

    logger.info("Lifecycle hooks registered")


def get_redis() -> Redis:
    if redis_client is None:
        raise RuntimeError("Redis is not initialized")

    return redis_client
