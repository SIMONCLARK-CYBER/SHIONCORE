
import html
import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal
from core.i18n import get_user_language, t

router = Router(name="notification_center")
logger = logging.getLogger("SHION_CORE.notifications")


async def ensure_table():
    async with SessionLocal() as session:
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS shion_notifications (
                id BIGSERIAL PRIMARY KEY,
                message TEXT NOT NULL,
                created_by BIGINT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                delivered_count INTEGER NOT NULL DEFAULT 0
            )
        """))
        await session.commit()


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


async def tr(user_id: int, key: str, **kwargs) -> str:
    language = await get_user_language(user_id)
    return t(language, key, **kwargs)


@router.message(Command("notify_admins"))
async def notify_admins(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    content = (message.text or "").partition(" ")[2].strip()

    if not content:
        await message.answer(
            await tr(message.from_user.id, "notification_usage")
        )
        return

    if len(content) > 3500:
        await message.answer(
            await tr(message.from_user.id, "notification_too_long")
        )
        return

    await ensure_table()

    delivered = 0

    for admin_id in settings.admins:
        try:
            language = await get_user_language(admin_id)
            translated_title = t(language, "notification_admin_title")

            await message.bot.send_message(
                admin_id,
                f"🔔 <b>{html.escape(translated_title)}</b>\n\n"
                f"{html.escape(content)}",
                parse_mode="HTML",
            )
            delivered += 1
        except Exception:
            logger.exception(
                "Could not deliver notification to admin %s",
                admin_id,
            )

    async with SessionLocal() as session:
        await session.execute(
            text("""
                INSERT INTO shion_notifications
                (message, created_by, delivered_count)
                VALUES (:message, :created_by, :delivered_count)
            """),
            {
                "message": content,
                "created_by": message.from_user.id,
                "delivered_count": delivered,
            },
        )
        await session.commit()

    await message.answer(
        await tr(
            message.from_user.id,
            "notification_sent",
            delivered=delivered,
            total=len(settings.admins),
        )
    )


@router.message(Command("notifications"))
async def notifications_history(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                SELECT id, message, created_by, created_at, delivered_count
                FROM shion_notifications
                ORDER BY id DESC
                LIMIT 10
            """)
        )
        rows = result.mappings().all()

    if not rows:
        await message.answer(
            await tr(message.from_user.id, "notifications_empty")
        )
        return

    lines = [
        "📨 " + await tr(message.from_user.id, "notifications_title"),
        "",
    ]

    for row in rows:
        created_at = row["created_at"].strftime("%Y-%m-%d %H:%M")
        content = html.escape(row["message"][:250])

        lines.append(
            f"🆔 <code>{row['id']}</code>\n"
            f"🕒 {created_at}\n"
            f"👤 <code>{row['created_by']}</code>\n"
            f"📬 {row['delivered_count']}\n"
            f"📝 {content}\n"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("notifications_clear"))
async def notifications_clear(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("DELETE FROM shion_notifications")
        )
        deleted = result.rowcount or 0
        await session.commit()

    await message.answer(
        await tr(
            message.from_user.id,
            "notifications_cleared",
            deleted=deleted,
        )
    )
