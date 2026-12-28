
import logging

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery

from database.activity import log_activity

logger = logging.getLogger("SHION_CORE.activity")


class ActivityLoggingMiddleware(BaseMiddleware):

    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)

        if user:
            try:
                if isinstance(event, Message):
                    text = event.text or event.caption or ""
                    action = (
                        text.split(maxsplit=1)[0][:100]
                        if text.startswith("/")
                        else "message"
                    )
                    details = "Message received"

                elif isinstance(event, CallbackQuery):
                    action = "button_click"
                    details = "Inline keyboard interaction"

                else:
                    action = "event"
                    details = type(event).__name__

                await log_activity(
                    telegram_id=user.id,
                    action=action,
                    details=details,
                )

            except Exception:
                logger.exception("Failed to record user activity")

        return await handler(event, data)
