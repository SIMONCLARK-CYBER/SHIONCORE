
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from core.redis import get_redis
from database.database import check_db

router = Router(name="system")


@router.message(Command("status"))
async def system_status(message: Message):
    postgres_status = "OFFLINE"
    redis_status = "OFFLINE"

    try:
        await check_db()
        postgres_status = "ONLINE"
    except Exception:
        pass

    try:
        await get_redis().ping()
        redis_status = "ONLINE"
    except Exception:
        pass

    overall = (
        "ONLINE"
        if postgres_status == "ONLINE" and redis_status == "ONLINE"
        else "DEGRADED"
    )

    await message.answer(
        "<b>SHION CORE SYSTEM STATUS</b>\n\n"
        f"System: <b>{overall}</b>\n"
        f"PostgreSQL: <b>{postgres_status}</b>\n"
        f"Redis: <b>{redis_status}</b>"
    )
