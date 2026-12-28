
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

@router.message(Command("graph"))
async def graph(message: Message):
    await message.answer("SHION GRAPH\nKnowledge Graph module is ready.")

