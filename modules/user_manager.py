import logging

from aiogram import Router, BaseMiddleware
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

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


async def init_user_table():
    async with SessionLocal() as session:
        await session.execute(text(CREATE_TABLE))
        await session.commit()


router.startup.register(init_user_table)


async def register_user(user) -> bool:
    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                INSERT INTO shion_managed_users
                (user_id, username, first_name)
                VALUES (:uid, :username, :first_name)
                ON CONFLICT (user_id)
                DO UPDATE SET
                    username = EXCLUDED.username,
                    first_name = EXCLUDED.first_name,
                    updated_at = NOW()
                RETURNING is_blocked
            """),
            {
                "uid": user.id,
                "username": user.username,
                "first_name": user.first_name,
            },
        )
        blocked = result.scalar_one()
        await session.commit()
        return bool(blocked)


class UserAccessMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)

        if not user:
            return await handler(event, data)

        try:
            blocked = await register_user(user)
        except Exception:
            logger.exception("User manager database error")
            blocked = False

        if blocked and not is_admin(user.id):
            if isinstance(event, Message):
                await event.answer("دسترسی شما به ربات مسدود شده است.")
            elif isinstance(event, CallbackQuery):
                await event.answer(
                    "دسترسی شما مسدود شده است.",
                    show_alert=True,
                )
            return

        return await handler(event, data)


# این middleware در core/router.py نصب می‌شود
access_middleware = UserAccessMiddleware()


def is_admin_message(message: Message) -> bool:
    return bool(message.from_user and is_admin(message.from_user.id))


def parse_user_id(message: Message) -> int | None:
    parts = (message.text or "").split()

    if len(parts) != 2 or not parts[1].isdecimal():
        return None

    uid = int(parts[1])
    return uid if uid < 2**63 else None


async def set_blocked(uid: int, blocked: bool) -> bool:
    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_managed_users
                SET is_blocked = :blocked, updated_at = NOW()
                WHERE user_id = :uid
            """),
            {"uid": uid, "blocked": blocked},
        )
        await session.commit()
        return bool(result.rowcount)


@router.message(Command("users"))
async def users_command(message: Message):
    if not is_admin_message(message):
        return

    async with SessionLocal() as session:
        result = await session.execute(text("""
            SELECT
                COUNT(*) AS total,
                COUNT(*) FILTER (WHERE is_blocked = TRUE) AS blocked,
                COUNT(*) FILTER (WHERE is_blocked = FALSE) AS active
            FROM shion_managed_users
        """))
        stats = result.mappings().one()

    await message.answer(
        "SHION CORE USER MANAGER\n\n"
        f"Total users: {stats['total']}\n"
        f"Active users: {stats['active']}\n"
        f"Blocked users: {stats['blocked']}"
    )


@router.message(Command("user_lookup"))
async def user_lookup(message: Message):
    if not is_admin_message(message):
        return

    uid = parse_user_id(message)

    if uid is None:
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
            {"uid": uid},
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
        f"Registered: {user['created_at']}",
        parse_mode=None,
    )


@router.message(Command("user_block"))
async def user_block(message: Message):
    if not is_admin_message(message):
        return

    uid = parse_user_id(message)

    if uid is None:
        await message.answer("Usage: /user_block USER_ID")
        return

    if is_admin(uid):
        await message.answer("Admin accounts cannot be blocked.")
        return

    await message.answer(
        "User blocked."
        if await set_blocked(uid, True)
        else "User not found. They must interact with the bot first."
    )


@router.message(Command("user_unblock"))
async def user_unblock(message: Message):
    if not is_admin_message(message):
        return

    uid = parse_user_id(message)

    if uid is None:
        await message.answer("Usage: /user_unblock USER_ID")
        return

    await message.answer(
        "User unblocked."
        if await set_blocked(uid, False)
        else "User not found."
    )
