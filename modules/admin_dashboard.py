
import logging
import platform
import time
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal
from core.security_core import require_admin


router = Router(name="admin_dashboard")
logger = logging.getLogger("SHION_CORE.admin_dashboard")

STARTED_AT = time.monotonic()


async def check_database():
    started = time.monotonic()

    async with SessionLocal() as session:
        await session.execute(text("SELECT 1"))

    return round((time.monotonic() - started) * 1000, 2)


@router.message(Command("admin_overview"))
async def admin_overview(message: Message):
    if not await require_admin(message):
        return

    try:
        db_latency = await check_database()
        uptime = int(time.monotonic() - STARTED_AT)

        hours, remainder = divmod(uptime, 3600)
        minutes, seconds = divmod(remainder, 60)

        report = (
            "SHION CORE — ADMIN OVERVIEW\n\n"
            "Status: ONLINE\n"
            f"Database: ONLINE ({db_latency} ms)\n"
            f"Uptime: {hours}h {minutes}m {seconds}s\n"
            f"Python: {platform.python_version()}\n"
            f"Platform: {platform.system()}\n"
            f"Admins configured: {len(settings.admins)}\n"
            f"Server time: "
            f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
        )

        await message.answer(report)

    except Exception:
        logger.exception("Admin overview failed")
        await message.answer(
            "Admin overview failed. Check server logs."
        )


@router.message(Command("admin_errors"))
async def admin_errors(message: Message):
    if not await require_admin(message):
        return

    await message.answer(
        "Error monitoring is available through /errors."
    )


@router.message(Command("admin_errors_clear"))
async def admin_errors_clear(message: Message):
    if not await require_admin(message):
        return

    await message.answer(
        "Use /errors_clear to clear the error monitor."
    )
