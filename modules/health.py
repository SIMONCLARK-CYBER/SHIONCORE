import logging
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal
from core.redis import get_redis
from core.system_monitor import get_system_stats

router = Router(name="health")

logger = logging.getLogger("SHION_CORE.health")


async def get_health_report():
    database_ok = False
    redis_ok = False

    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
        database_ok = True
    except Exception:
        logger.exception("Database health check failed")

    try:
        redis_ok = bool(await get_redis().ping())
    except Exception:
        logger.exception("Redis health check failed")

    return {
        "status": "online" if database_ok and redis_ok else "degraded",
        "database": database_ok,
        "redis": redis_ok,
        "system": get_system_stats(),
        "time": datetime.now(timezone.utc).isoformat(),
    }


@router.message(Command("health"))
async def health_command(message: Message):
    if message.from_user.id not in settings.admins:
        await message.answer("Access denied.")
        return

    report = await get_health_report()
    system = report["system"]

    lines = [
        "⚙️ <b>SHION CORE HEALTH</b>",
        "",
        f"Status: <b>{report['status'].upper()}</b>",
        f"Database: {'🟢 Online' if report['database'] else '🔴 Offline'}",
        f"Redis: {'🟢 Online' if report['redis'] else '🔴 Offline'}",
        "",
    ]

    if system.get("status") != "error":
        lines.extend([
            f"CPU: {system['cpu_percent']}%",
            f"RAM: {system['ram_percent']}%",
            f"Disk: {system['disk_percent']}%",
            f"Process RAM: {system['process_ram_mb']} MB",
        ])
    else:
        lines.append("System metrics unavailable.")

    await message.answer("\n".join(lines))