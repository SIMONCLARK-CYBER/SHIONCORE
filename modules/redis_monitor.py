
import logging
import time

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from redis.asyncio import Redis

from app.config import settings

router = Router(name="redis_monitor")
logger = logging.getLogger("SHION_CORE.redis_monitor")


@router.message(Command("redis_status"))
async def redis_status(message: Message):
    if not message.from_user or message.from_user.id not in settings.admins:
        return

    client = Redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
    )

    started = time.perf_counter()

    try:
        await client.ping()
        latency = (time.perf_counter() - started) * 1000

        await message.answer(
            "⚡ <b>REDIS STATUS</b>\n\n"
            "🟢 Redis: ONLINE\n"
            f"⚡ Response time: {latency:.2f} ms",
            parse_mode="HTML",
        )

    except Exception as exc:
        logger.exception("Redis health check failed")

        await message.answer(
            "⚡ <b>REDIS STATUS</b>\n\n"
            "🔴 Redis: OFFLINE\n"
            f"⚠️ Error: <code>{type(exc).__name__}</code>",
            parse_mode="HTML",
        )

    finally:
        await client.aclose()
