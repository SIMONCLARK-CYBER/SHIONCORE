import asyncio
import logging

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton,
)

from app.bot import bot, dp
from app.config import settings
from core.router import router
from core.logger import setup_logger
from database.database import init_db, close_db

logger = logging.getLogger("SHION_CORE")

start_router = Router(name="start")

main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="GRAPH"), KeyboardButton(text="DOWNLOAD")],
        [KeyboardButton(text="MEMORY"), KeyboardButton(text="FLOW")],
        [KeyboardButton(text="VAULT"), KeyboardButton(text="RADAR")],
        [KeyboardButton(text="LAB"), KeyboardButton(text="AGENTS")],
    ],
    resize_keyboard=True,
    input_field_placeholder="Select a SHION module...",
)


@start_router.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "<b>SHION CORE</b>\n\n"
        "Unified Intelligence Platform\n"
        "Select a module below:",
        reply_markup=main_menu,
    )


async def main():
    setup_logger()

    try:
        await init_db()
        logger.info("Database initialized")

        dp.include_router(start_router)
        dp.include_router(router)

        logger.info("SHION CORE started")
        await dp.start_polling(bot)

    except Exception:
        logger.exception("Application startup failed")
        raise

    finally:
        await close_db()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())