

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from datetime import datetime, timezone

router = Router()


@router.message(Command("radar"))
async def radar(message: Message):
    now = datetime.now(timezone.utc)

    await message.answer(
        "SHION RADAR\n\n"
        f"UTC: {now.strftime('%Y-%m-%d %H:%M:%S')}\n"
        "System status: Operational"
    )
