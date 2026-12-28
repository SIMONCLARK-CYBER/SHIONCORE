
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

@router.message(Command("memory"))
async def memory(message: Message):
    await message.answer("SHION MEMORY\nMemory module is ready.")

