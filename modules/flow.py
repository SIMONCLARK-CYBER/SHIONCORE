
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

@router.message(Command("flow"))
async def flow(message: Message):
    await message.answer("SHION FLOW\nAutomation module is ready.")

