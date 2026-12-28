
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, func

from app.config import settings
from database.database import SessionLocal
from database.models import User

router = Router(name="users")


def is_admin(message: Message) -> bool:
    return bool(
        message.from_user
        and message.from_user.id in settings.admins
    )


@router.message(Command("users"))
async def users_command(message: Message):
    if not is_admin(message):
        await message.answer("⛔ Access denied.")
        return

    async with SessionLocal() as session:
        total = await session.scalar(
            select(func.count(func.distinct(User.telegram_id)))
        )

        result = await session.scalars(
            select(User)
            .order_by(User.id.desc())
            .limit(20)
        )
        users = result.all()

    lines = [
        "👥 <b>SHION CORE — USERS</b>",
        "",
        f"Total unique users: <b>{total or 0}</b>",
        f"Showing: <b>{len(users)}</b>",
        "",
    ]

    for user in users:
        username = (
            f"@{user.username}"
            if user.username
            else "No username"
        )
        lines.append(
            f"• <b>{user.first_name or 'Unknown'}</b> — {username}\n"
            f"  Telegram ID: <code>{user.telegram_id}</code>"
        )

    await message.answer("\n".join(lines))


@router.message(Command("user"))
async def user_lookup_command(message: Message):
    if not is_admin(message):
        await message.answer("⛔ Access denied.")
        return

    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer(
            "Usage: <code>/user TELEGRAM_ID</code>"
        )
        return

    telegram_id = int(parts[1])

    async with SessionLocal() as session:
        user = await session.scalar(
            select(User).where(User.telegram_id == telegram_id)
        )

    if user is None:
        await message.answer("User not found.")
        return

    username = (
        f"@{user.username}"
        if user.username
        else "No username"
    )

    await message.answer(
        "👤 <b>USER DETAILS</b>\n\n"
        f"Name: <b>{user.first_name or 'Unknown'}</b>\n"
        f"Username: {username}\n"
        f"Telegram ID: <code>{user.telegram_id}</code>\n"
        f"Internal ID: <code>{user.id}</code>\n"
        f"Language: <code>{user.language_code}</code>"
    )
