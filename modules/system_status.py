import asyncio
import logging
import time

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import text
from redis.asyncio import Redis

from app.config import settings
from database.database import SessionLocal

router = Router(name="system_status")
logger = logging.getLogger("SHION_CORE.system_status")


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


async def check_database():
    start = time.perf_counter()

    try:
        async with SessionLocal() as session:
            await asyncio.wait_for(
                session.execute(text("SELECT 1")),
                timeout=5
            )

        return True, round((time.perf_counter() - start) * 1000)

    except Exception as exc:
        return False, str(exc)[:250]


async def check_redis():
    client = Redis.from_url(settings.REDIS_URL)

    try:
        start = time.perf_counter()
        await asyncio.wait_for(client.ping(), timeout=5)

        return True, round((time.perf_counter() - start) * 1000)

    except Exception as exc:
        return False, str(exc)[:250]

    finally:
        await client.aclose()


@router.message(Command("system_status"))
async def system_status(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    db_ok, db_info = await check_database()
    redis_ok, redis_info = await check_redis()

    telegram_ok = False
    telegram_info = ""

    try:
        start = time.perf_counter()

        await asyncio.wait_for(
            message.bot.get_me(),
            timeout=10
        )

        telegram_ok = True
        telegram_info = f"{round((time.perf_counter() - start) * 1000)} ms"

    except Exception as exc:
        telegram_info = f"{type(exc).__name__}: {str(exc)[:250]}"
        logger.exception("Telegram API check failed")

    status = "HEALTHY" if db_ok and redis_ok and telegram_ok else "DEGRADED"

    report = (
        f"SHION CORE SYSTEM STATUS\n\n"
        f"Overall: {status}\n\n"
        f"PostgreSQL: {'ONLINE' if db_ok else 'OFFLINE'}\n"
        f"Details: {db_info}\n\n"
        f"Redis: {'ONLINE' if redis_ok else 'OFFLINE'}\n"
        f"Details: {redis_info}\n\n"
        f"Telegram API: {'ONLINE' if telegram_ok else 'OFFLINE'}\n"
        f"Details: {telegram_info}"
    )

    await message.answer(report)