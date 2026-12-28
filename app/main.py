
import asyncio
import logging

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from app.bot import bot, dp
from core.router import router
from core.logger import setup_logger
from core.redis import init_redis, close_redis
from database.database import init_db, close_db

logger = logging.getLogger("SHION_CORE")

start_router = Router(name="start")


@start_router.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "<b>SHION CORE</b>\n\n"
        "Unified Intelligence Platform\n"
        "Select a module below."
    )


async def main():
    setup_logger()

    try:
        await init_db()
        logger.info("PostgreSQL connected")

        await init_redis()
        logger.info("Redis connected")

        dp.include_router(start_router)
        dp.include_router(router)

        logger.info("SHION CORE started")
        await dp.start_polling(bot)

    except Exception:
        logger.exception("Application startup failed")
        raise

    finally:
        await close_redis()
        await close_db()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
