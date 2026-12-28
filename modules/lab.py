
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

@router.message(Command("lab"))
async def lab(message: Message):
    await message.answer("SHION LAB\nExperiment module is ready.")

