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
        await message.answer("دسترسی غیرمجاز.")
        return

    started = time.perf_counter()

    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
            elapsed = (time.perf_counter() - started) * 1000

        await message.answer(
            "SHION DATABASE MONITOR\n\n"
            "PostgreSQL: ONLINE\n"
            f"Response time: {elapsed:.2f} ms\n"
            "Connection: SUCCESS"
        )

    except Exception:
        logger.exception("Database monitor failed")
        await message.answer(
            "SHION DATABASE MONITOR\n\n"
            "PostgreSQL: OFFLINE\n"
            "Connection: FAILED"
        )