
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
    started = time.perf_counter()

    async with SessionLocal() as session:
        await asyncio.wait_for(
            session.execute(text("SELECT 1")),
            timeout=5,
        )

    return (time.perf_counter() - started) * 1000


async def check_redis():
    client = Redis.from_url(
        settings.REDIS_URL,
        socket_connect_timeout=5,
        socket_timeout=5,
    )

    try:
        started = time.perf_counter()
        await asyncio.wait_for(client.ping(), timeout=5)
        return (time.perf_counter() - started) * 1000
    finally:
        await client.aclose()


async def check_telegram(bot):
    started = time.perf_counter()
    await asyncio.wait_for(bot.get_me(), timeout=5)
    return (time.perf_counter() - started) * 1000


@router.message(Command("system_status"))
async def system_status(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("دسترسی غیرمجاز.")
        return

    checks = [
        ("PostgreSQL", check_database()),
        ("Redis", check_redis()),
        ("Telegram API", check_telegram(message.bot)),
    ]

    results = []

    for name, check in checks:
        try:
            latency = await check
            results.append(f"✅ {name}: ONLINE ({latency:.1f} ms)")
        except Exception:
            logger.exception("%s health check failed", name)
            results.append(f"❌ {name}: OFFLINE")

    online = sum(item.startswith("✅") for item in results)
    overall = "HEALTHY" if online == 3 else "DEGRADED"

    report = (
        "SHION CORE — SYSTEM STATUS\n\n"
        f"Overall: {overall}\n"
        f"Services: {online}/3 online\n\n"
        + "\n".join(results)
    )

    await message.answer(report)
