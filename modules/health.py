
import asyncio
import logging
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal

router = Router(name="health")
logger = logging.getLogger("SHION_CORE.health")


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


async def check_database():
    async with SessionLocal() as session:
        await asyncio.wait_for(
            session.execute(text("SELECT 1")),
            timeout=5,
        )
    return True


async def check_telegram(message: Message):
    await asyncio.wait_for(message.bot.get_me(), timeout=5)
    return True


@router.message(Command("health"))
async def health_command(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("دسترسی غیرمجاز.")
        return

    database_status = "❌ Offline"
    telegram_status = "❌ Offline"

    try:
        await check_database()
        database_status = "✅ Online"
    except Exception:
        logger.exception("Database health check failed")

    try:
        await check_telegram(message)
        telegram_status = "✅ Online"
    except Exception:
        logger.exception("Telegram health check failed")

    healthy = (
        database_status.startswith("✅")
        and telegram_status.startswith("✅")
    )

    status = "🟢 HEALTHY" if healthy else "🔴 DEGRADED"

    report = (
        "SHION CORE — HEALTH CHECK\n\n"
        f"Status: {status}\n"
        f"PostgreSQL: {database_status}\n"
        f"Telegram API: {telegram_status}\n\n"
        f"Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
    )

    await message.answer(report)
