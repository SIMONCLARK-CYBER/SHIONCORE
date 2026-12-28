
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from core.redis import get_redis
from database.database import check_db

router = Router(name="system")


@router.message(Command("status"))
async def system_status(message: Message):
    postgres = "OFFLINE"
    redis = "OFFLINE"

    try:
        await check_db()
        postgres = "ONLINE"
    except Exception:
        pass

    try:
        await get_redis().ping()
        redis = "ONLINE"
    except Exception:
        pass

    status = "ONLINE" if postgres == "ONLINE" and redis == "ONLINE" else "DEGRADED"

    await message.answer(
        "<b>SHION CORE STATUS</b>\n\n"
        f"System: <b>{status}</b>\n"
        f"PostgreSQL: <b>{postgres}</b>\n"
        f"Redis: <b>{redis}</b>"
    )
