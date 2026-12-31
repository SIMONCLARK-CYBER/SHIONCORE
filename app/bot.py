from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.config import settings
from core.security_core import install_security
from modules.user_manager import access_middleware
from modules.menu_inputs import register_menu_inputs

bot = Bot(
    token=settings.BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)

dp = Dispatcher()

# روی Dispatcher نصب می‌شود تا همه‌ی پیام‌ها و دکمه‌ها را پوشش دهد
install_security(dp)
dp.message.outer_middleware(access_middleware)
dp.callback_query.outer_middleware(access_middleware)

# قبل از هندلرهای main.py ثبت می‌شود تا این دکمه‌ها را اول بگیرد
register_menu_inputs(dp)
