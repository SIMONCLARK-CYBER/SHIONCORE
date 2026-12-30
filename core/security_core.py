
import logging

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
from redis.exceptions import RedisError

from app.config import settings
from core.redis_manager import get_redis


logger = logging.getLogger("SHION_CORE.security")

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

    if event_type == "callback":
        limit = CALLBACK_LIMIT
        window = CALLBACK_WINDOW
    else:
        limit = MESSAGE_LIMIT
        window = MESSAGE_WINDOW

    redis = get_redis()

    key = f"shion:ratelimit:{event_type}:{user_id}"

    script = """
    local current = redis.call('INCR', KEYS[1])

    if current == 1 then
        redis.call('EXPIRE', KEYS[1], ARGV[1])
    end

    return current
    """

    count = await redis.eval(
        script,
        1,
        key,
        window,
    )

    if count > limit:
        audit_event(
            "rate_limit_exceeded",
            user_id,
            event_type,
        )
        return False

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

        event_type = (
            "callback"
            if isinstance(event, CallbackQuery)
            else "message"
        )

        try:
            allowed = await check_rate_limit(
                user.id,
                event_type,
            )

        except RedisError:
            logger.exception("Rate limiter Redis error")

            # Fail closed: do not process requests if
            # distributed rate limiting is unavailable.
            if isinstance(event, Message):
                await event.answer(
                    "Service temporarily unavailable."
                )
            elif isinstance(event, CallbackQuery):
                await event.answer(
                    "Service temporarily unavailable.",
                    show_alert=True,
                )
            return

        except RuntimeError:
            logger.exception("Redis is not initialized")

            if isinstance(event, Message):
                await event.answer(
                    "Service temporarily unavailable."
                )
            elif isinstance(event, CallbackQuery):
                await event.answer(
                    "Service temporarily unavailable.",
                    show_alert=True,
                )
            return

        if not allowed:
            if isinstance(event, Message):
                await event.answer(
                    "Too many requests. Please wait."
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

    logger.info(
        "SHION CORE distributed security middleware installed"
    )
