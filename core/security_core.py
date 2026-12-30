
import logging
from datetime import datetime, timezone

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
from redis.exceptions import RedisError

from sqlalchemy import (
    BigInteger,
    DateTime,
    Integer,
    String,
    Text,
    select,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.config import settings
from core.redis import get_redis
from database.database import SessionLocal
from database.models import Base


logger = logging.getLogger("SHION_CORE.security")

MESSAGE_LIMIT = 10
MESSAGE_WINDOW = 10

CALLBACK_LIMIT = 20
CALLBACK_WINDOW = 10


class SecurityAuditLog(Base):
    __tablename__ = "shion_security_audit_logs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        index=True,
    )

    event: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    details: Mapped[str] = mapped_column(
        Text,
        default="",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


async def save_audit_event(
    event: str,
    user_id: int | None = None,
    details: str = "",
):
    try:
        async with SessionLocal() as session:
            record = SecurityAuditLog(
                event=event[:100],
                user_id=user_id,
                details=details[:2000],
            )

            session.add(record)
            await session.commit()

    except Exception:
        logger.exception("Could not save security audit event")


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

    import asyncio

    try:
        loop = asyncio.get_running_loop()
        loop.create_task(
            save_audit_event(event, user_id, details)
        )
    except RuntimeError:
        logger.error("No running event loop for audit persistence")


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

        except (RedisError, RuntimeError):
            logger.exception("Rate limiter Redis error")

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


async def get_audit_logs(limit: int = 30):
    async with SessionLocal() as session:
        result = await session.scalars(
            select(SecurityAuditLog)
            .order_by(desc(SecurityAuditLog.id))
            .limit(min(max(limit, 1), 100))
        )

        return result.all()


def install_security(router):
    router.message.outer_middleware(
        SecurityMiddleware()
    )

    router.callback_query.outer_middleware(
        SecurityMiddleware()
    )

    logger.info(
        "SHION CORE security middleware installed"
    )


