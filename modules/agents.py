
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

@router.message(Command("agents"))
async def agents(message: Message):
    await message.answer("SHION AGENTS\nAgent module is ready.")

