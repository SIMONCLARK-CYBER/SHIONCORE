
import asyncio
import logging
import time
from collections import defaultdict, deque

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery

from app.config import settings


logger = logging.getLogger("SHION_CORE.security")

# In-memory rate-limit storage
_requests = defaultdict(deque)
_rate_lock = asyncio.Lock()

# Limits
MESSAGE_LIMIT = 10
MESSAGE_WINDOW = 10

CALLBACK_LIMIT = 20
CALLBACK_WINDOW = 10


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


def audit_event(
    event: str,
    user_id: int | None = None,
    details: str = "",
):
    logger.warning(
        "SECURITY_EVENT | event=%s | user_id=%s | details=%s",
        event,
        user_id,
        details[:300],
    )


async def check_rate_limit(
    user_id: int,
    event_type: str = "message",
) -> bool:
    now = time.monotonic()

    if event_type == "callback":
        limit = CALLBACK_LIMIT
        window = CALLBACK_WINDOW
    else:
        limit = MESSAGE_LIMIT
        window = MESSAGE_WINDOW

    key = f"{event_type}:{user_id}"

    async with _rate_lock:
        requests = _requests[key]

        while requests and now - requests[0] > window:
            requests.popleft()

        if len(requests) >= limit:
            audit_event(
                "rate_limit_exceeded",
                user_id,
                event_type,
            )
            return False

        requests.append(now)
        return True


class SecurityMiddleware(BaseMiddleware):

    async def __call__(
        self,
        handler,
        event,
        data,
    ):
        user = getattr(event, "from_user", None)

        if user is None:
            return await handler(event, data)

        if isinstance(event, CallbackQuery):
            event_type = "callback"
        else:
            event_type = "message"

        allowed = await check_rate_limit(
            user.id,
            event_type,
        )

        if not allowed:
            if isinstance(event, Message):
                await event.answer(
                    "Too many requests. Please wait a moment."
                )

            elif isinstance(event, CallbackQuery):
                await event.answer(
                    "Too many requests. Please wait.",
                    show_alert=True,
                )

            return

        return await handler(event, data)


async def require_admin(event) -> bool:
    user = getattr(event, "from_user", None)

    if user is None:
        return False

    if not is_admin(user.id):
        audit_event(
            "unauthorized_admin_access",
            user.id,
        )

        if isinstance(event, Message):
            await event.answer("Access denied.")

        elif isinstance(event, CallbackQuery):
            await event.answer(
                "Access denied.",
                show_alert=True,
            )

        return False

    return True


def install_security(router):
    router.message.outer_middleware(
        SecurityMiddleware()
    )

    router.callback_query.outer_middleware(
        SecurityMiddleware()
    )

    logger.info("SHION CORE security middleware installed")
