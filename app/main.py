
import asyncio
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from app.bot import bot, dp
from core.router import router
from core.logger import setup_logger

start_router = Router()

@start_router.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "Welcome to SHION CORE.\n\n"
        "Your system is online."
    )

async def main():
    setup_logger()

    dp.include_router(start_router)
    dp.include_router(router)

    print("SHION CORE is running...")

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
