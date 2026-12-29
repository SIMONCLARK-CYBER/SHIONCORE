import logging
import time

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings

router = Router(name="redis_monitor")
logger = logging.getLogger("SHION_CORE.redis_monitor")


@router.message(Command("redis_status"))
async def redis_status(message: Message):
    if not message.from_user or message.from_user.id not in settings.admins:
        await message.answer("دسترسی غیرمجاز.")
        return

    try:
        from redis.asyncio import Redis

        client = Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=5,
            socket_timeout=5,
            decode_responses=True,
        )

        started = time.perf_counter()
        result = await client.ping()
        latency = (time.perf_counter() - started) * 1000

        await client.aclose()

        await message.answer(
            "SHION REDIS MONITOR\n\n"
            f"Status: {'ONLINE' if result else 'OFFLINE'}\n"
            f"PING: {latency:.2f} ms"
        )

    except Exception:
        logger.exception("Redis health check failed")
        await message.answer(
            "SHION REDIS MONITOR\n\n"
            "Status: OFFLINE\n"
            "Connection: FAILED"
        )