
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

@router.message(Command("radar"))
async def radar(message: Message):
    await message.answer("SHION RADAR\nMonitoring module is ready.")

