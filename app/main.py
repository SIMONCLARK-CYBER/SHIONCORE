
import asyncio

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton

from app.bot import bot, dp
from core.router import router
from core.logger import setup_logger

start_router = Router()

main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="GRAPH"),
            KeyboardButton(text="DOWNLOAD"),
        ],
        [
            KeyboardButton(text="MEMORY"),
            KeyboardButton(text="FLOW"),
        ],
        [
            KeyboardButton(text="VAULT"),
            KeyboardButton(text="RADAR"),
        ],
        [
            KeyboardButton(text="LAB"),
            KeyboardButton(text="AGENTS"),
        ],
    ],
    resize_keyboard=True,
    input_field_placeholder="Select a SHION module..."
)

@start_router.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "SHION CORE\n\n"
        "Unified Intelligence Platform\n"
        "Select a module below:",
        reply_markup=main_menu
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
