
import logging
import time

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal

router = Router(name="database_monitor")
logger = logging.getLogger("SHION_CORE.database_monitor")


@router.message(Command("db_status"))
async def database_status(message: Message):
    if not message.from_user or message.from_user.id not in settings.admins:
        return

    started = time.perf_counter()

    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))

        latency = (time.perf_counter() - started) * 1000

        await message.answer(
            "🗄 <b>DATABASE STATUS</b>\n\n"
            "🟢 PostgreSQL: ONLINE\n"
            f"⚡ Response time: {latency:.2f} ms",
            parse_mode="HTML",
        )

    except Exception as exc:
        logger.exception("Database health check failed")

        await message.answer(
            "🗄 <b>DATABASE STATUS</b>\n\n"
            "🔴 PostgreSQL: OFFLINE\n"
            f"⚠️ Error: <code>{type(exc).__name__}</code>",
            parse_mode="HTML",
        )
