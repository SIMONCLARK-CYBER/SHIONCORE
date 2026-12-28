
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

@router.message(Command("vault"))
async def vault(message: Message):
    await message.answer("SHION VAULT\nSecure storage module is ready.")

