
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings
from database.activity import get_recent_activities

router = Router(name="logs")


@router.message(Command("logs"))
async def logs_command(message: Message):
    if not message.from_user or message.from_user.id not in settings.admins:
        await message.answer("⛔ Access denied.")
        return

    try:
        logs = await get_recent_activities(20)

        if not logs:
            await message.answer("📋 No activity records found.")
            return

        lines = [
            "📋 <b>SHION CORE — ACTIVITY LOG</b>",
            "",
        ]

        for item in logs:
            details = item.details or "-"
            timestamp = (
                item.created_at.strftime("%Y-%m-%d %H:%M")
                if item.created_at
                else "Unknown"
            )

            lines.append(
                f"• <b>{item.action}</b>\n"
                f"ID: <code>{item.telegram_id}</code>\n"
                f"Details: {details[:150]}\n"
                f"Time: {timestamp}\n"
            )

        output = "\n".join(lines)

        # Telegram message limit protection
        for start in range(0, len(output), 3500):
            await message.answer(output[start:start + 3500])

    except Exception:
        await message.answer("⚠️ Unable to load activity logs.")
