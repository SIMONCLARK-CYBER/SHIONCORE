
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError


logger = logging.getLogger("SHION_CORE.notifications")


async def send_notification(
    bot: Bot,
    chat_id: int,
    message: str,
    parse_mode: str | None = None,
) -> bool:
    if not message or not message.strip():
        return False

    try:
        await bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode=parse_mode,
        )
        return True

    except TelegramAPIError:
        logger.exception(
            "Notification delivery failed | chat_id=%s",
            chat_id,
        )
        return False


async def notify_admins(
    bot: Bot,
    admin_ids: list[int],
    message: str,
) -> dict:
    results = {}

    for admin_id in admin_ids:
        results[admin_id] = await send_notification(
            bot=bot,
            chat_id=admin_id,
            message=message,
        )

    return results
