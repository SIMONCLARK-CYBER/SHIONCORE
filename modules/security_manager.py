import logging
from collections import deque
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings

router = Router(name="security_manager")

logger = logging.getLogger("SHION_CORE.security")

SECURITY_EVENTS = deque(maxlen=100)


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


def record_event(event: str, user_id: int):
    timestamp = datetime.now(timezone.utc).isoformat()

    SECURITY_EVENTS.append({
        "time": timestamp,
        "event": event,
        "user_id": user_id,
    })

    logger.warning(
        "SECURITY EVENT | user_id=%s | event=%s",
        user_id,
        event,
    )


@router.message(Command("security_status"))
async def security_status(message: Message):
    if not message.from_user:
        return

    if not is_admin(message.from_user.id):
        record_event("unauthorized_security_status", message.from_user.id)
        return

    token_configured = bool(settings.BOT_TOKEN.strip())
    encryption_configured = bool(settings.ENCRYPTION_KEY.strip())
    encryption_length_ok = len(settings.ENCRYPTION_KEY.strip()) >= 32

    report = (
        "SHION CORE SECURITY STATUS\n\n"
        f"Admin accounts: {len(settings.admins)}\n"
        f"Bot token: {'CONFIGURED' if token_configured else 'MISSING'}\n"
        f"Encryption key: {'CONFIGURED' if encryption_configured else 'MISSING'}\n"
        f"Encryption key length: {'OK' if encryption_length_ok else 'CHECK REQUIRED'}\n"
        f"Security event buffer: {len(SECURITY_EVENTS)}/100\n"
    )

    record_event("security_status_checked", message.from_user.id)

    await message.answer(report)


@router.message(Command("security_events"))
async def security_events(message: Message):
    if not message.from_user:
        return

    if not is_admin(message.from_user.id):
        record_event("unauthorized_security_events", message.from_user.id)
        return

    if not SECURITY_EVENTS:
        await message.answer("No security events recorded.")
        return

    lines = ["SHION CORE SECURITY EVENTS\n"]

    for item in list(SECURITY_EVENTS)[-10:]:
        lines.append(
            f"Time: {item['time']}\n"
            f"User ID: {item['user_id']}\n"
            f"Event: {item['event']}\n"
        )

    await message.answer("\n".join(lines)[:4000])


@router.message(Command("security_check"))
async def security_check(message: Message):
    if not message.from_user:
        return

    if not is_admin(message.from_user.id):
        record_event("unauthorized_security_check", message.from_user.id)
        return

    admins = settings.admins

    if not admins:
        await message.answer(
            "SECURITY WARNING\n\n"
            "No admin IDs are configured.\n"
            "Set ADMIN_IDS in the environment."
        )
        return

    report = (
        "SECURITY CONFIGURATION CHECK\n\n"
        f"Admin configuration: OK\n"
        f"Admin count: {len(admins)}\n"
        f"Duplicate admin IDs: {'YES' if len(admins) != len(set(admins)) else 'NO'}\n"
        f"Encryption key configured: {'YES' if settings.ENCRYPTION_KEY.strip() else 'NO'}\n"
    )

    record_event("security_configuration_checked", message.from_user.id)

    await message.answer(report)