import logging

from aiogram import Router, BaseMiddleware
from aiogram.filters import Command
from aiogram.types import Message

from sqlalchemy import text

from database.database import SessionLocal
from app.config import settings


router = Router(name="user_manager")
logger = logging.getLogger("SHION_CORE.user_manager")


CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS shion_managed_users (
    user_id BIGINT PRIMARY KEY,
    username VARCHAR(255),
    first_name VARCHAR(255),
    is_blocked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


async def register_user(user):
    async with SessionLocal() as session:
        await session.execute(text(CREATE_TABLE))

        await session.execute(
            text("""
                INSERT INTO shion_managed_users
                (user_id, username, first_name)
                VALUES (:uid, :username, :first_name)
                ON CONFLICT (user_id)
                DO UPDATE SET
                    username = EXCLUDED.username,
                    first_name = EXCLUDED.first_name,
                    updated_at = NOW()
            """),
            {
                "uid": user.id,
                "username": user.username,
                "first_name": user.first_name,
            }
        )

        result = await session.execute(
            text("""
                SELECT is_blocked
                FROM shion_managed_users
                WHERE user_id = :uid
            """),
            {"uid": user.id}
        )

        blocked = result.scalar_one_or_none()

        await session.commit()
        return bool(blocked)


class UserAccessMiddleware(BaseMiddleware):

    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)

        if not user:
            return await handler(event, data)

        try:
            blocked = await register_user(user)

            if blocked and not is_admin(user.id):
                if isinstance(event, Message):
                    await event.answer(
                        "دسترسی شما به ربات مسدود شده است."
                    )
                elif hasattr(event, "answer"):
                    await event.answer(
                        "دسترسی شما مسدود شده است.",
                        show_alert=True
                    )
                return

        except Exception:
            logger.exception("User manager database error")

        return await handler(event, data)


access_middleware = UserAccessMiddleware()

router.message.outer_middleware(access_middleware)
router.callback_query.outer_middleware(access_middleware)


@router.message(Command("users"))
async def users_command(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    async with SessionLocal() as session:
        await session.execute(text(CREATE_TABLE))

        result = await session.execute(text("""
            SELECT
                COUNT(*) AS total,
                COUNT(*) FILTER (WHERE is_blocked = TRUE) AS blocked,
                COUNT(*) FILTER (WHERE is_blocked = FALSE) AS active
            FROM shion_managed_users
        """))

        stats = result.mappings().one()
        await session.commit()

    await message.answer(
        "SHION CORE USER MANAGER\n\n"
        f"Total users: {stats['total']}\n"
        f"Active users: {stats['active']}\n"
        f"Blocked users: {stats['blocked']}"
    )


@router.message(Command("user_lookup"))
async def user_lookup(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    parts = (message.text or "").split()

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /user_lookup USER_ID")
        return

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                SELECT user_id, username, first_name,
                       is_blocked, created_at
                FROM shion_managed_users
                WHERE user_id = :uid
            """),
            {"uid": int(parts[1])}
        )

        user = result.mappings().first()

    if not user:
        await message.answer("User not found.")
        return

    await message.answer(
        "USER DETAILS\n\n"
        f"ID: {user['user_id']}\n"
        f"Username: @{user['username'] or 'None'}\n"
        f"Name: {user['first_name'] or 'Unknown'}\n"
        f"Blocked: {'YES' if user['is_blocked'] else 'NO'}\n"
        f"Registered: {user['created_at']}"
    )


@router.message(Command("user_block"))
async def user_block(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    parts = (message.text or "").split()

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /user_block USER_ID")
        return

    uid = int(parts[1])

    if is_admin(uid):
        await message.answer("Admin accounts cannot be blocked.")
        return

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_managed_users
                SET is_blocked = TRUE, updated_at = NOW()
                WHERE user_id = :uid
            """),
            {"uid": uid}
        )
        await session.commit()

    await message.answer(
        "User blocked." if result.rowcount else
        "User not found. They must interact with the bot first."
    )


@router.message(Command("user_unblock"))
async def user_unblock(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    parts = (message.text or "").split()

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /user_unblock USER_ID")
        return

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_managed_users
                SET is_blocked = FALSE, updated_at = NOW()
                WHERE user_id = :uid
            """),
            {"uid": int(parts[1])}
        )
        await session.commit()

    await message.answer(
        "User unblocked." if result.rowcount else "User not found."
    )