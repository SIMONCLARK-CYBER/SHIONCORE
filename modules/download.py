
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

@router.message(Command("download"))
async def download(message: Message):
    await message.answer(
        "SHION DOWNLOAD\nSend a supported, downloadable media URL."
    )

