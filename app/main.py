
import asyncio
from app.bot import bot, dp
from core.router import router
from core.logger import setup_logger


async def main():
    setup_logger()
    dp.include_router(router)

    print("SHION CORE is starting...")

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
