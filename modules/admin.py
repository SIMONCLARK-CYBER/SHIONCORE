
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from sqlalchemy import select, func

from app.config import settings
from database.database import SessionLocal
from database.models import User, Memory, Workflow
from modules.health import get_health_report
from core.statistics import get_system_statistics


router = Router(name="admin")


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


def admin_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⚙️ System Health",
                    callback_data="admin:health",
                ),
                InlineKeyboardButton(
                    text="📊 Statistics",
                    callback_data="admin:stats",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="👥 Users",
                    callback_data="admin:users",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🔄 Refresh Panel",
                    callback_data="admin:home",
                ),
            ],
        ]
    )


@router.message(Command("admin"))
async def admin_panel(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("⛔ Access denied.")
        return

    await message.answer(
        "🛡 <b>SHION CORE ADMIN PANEL</b>\n\n"
        "Welcome to the control center.\n"
        "Select a section:",
        reply_markup=admin_keyboard(),
    )


@router.callback_query(F.data.startswith("admin:"))
async def admin_callbacks(callback: CallbackQuery):
    if not callback.from_user or not is_admin(callback.from_user.id):
        await callback.answer("Access denied.", show_alert=True)
        return

    action = callback.data.split(":", 1)[1]

    await callback.answer()

    if action == "home":
        await callback.message.edit_text(
            "🛡 <b>SHION CORE ADMIN PANEL</b>\n\n"
            "Select a section:",
            reply_markup=admin_keyboard(),
        )
        return

    if action == "health":
        report = await get_health_report()
        system = report["system"]

        lines = [
            "⚙️ <b>SYSTEM HEALTH</b>",
            "",
            f"Status: <b>{report['status'].upper()}</b>",
            f"Database: {'🟢 Online' if report['database'] else '🔴 Offline'}",
            f"Redis: {'🟢 Online' if report['redis'] else '🔴 Offline'}",
        ]

        if system.get("status") != "error":
            lines.extend([
                f"CPU: {system['cpu_percent']}%",
                f"RAM: {system['ram_percent']}%",
                f"Disk: {system['disk_percent']}%",
            ])

        await callback.message.answer(
            "\n".join(lines),
            reply_markup=admin_keyboard(),
        )
        return

    if action == "stats":
        stats = await get_system_statistics()

        await callback.message.answer(
            "📊 <b>SHION CORE STATISTICS</b>\n\n"
            f"👥 Users: <b>{stats['users']}</b>\n"
            f"🧠 Memories: <b>{stats['memories']}</b>\n"
            f"🔄 Workflows: <b>{stats['workflows']}</b>\n"
            f"🟢 Active workflows: <b>{stats['active_workflows']}</b>\n"
            f"🕸 Graph nodes: <b>{stats['graph_nodes']}</b>\n"
            f"🔐 Vault items: <b>{stats['vault_items']}</b>\n"
            f"📡 Radar alerts: <b>{stats['radar_alerts']}</b>\n"
            f"🧪 Lab records: <b>{stats['lab_records']}</b>",
            reply_markup=admin_keyboard(),
        )
        return

    if action == "users":
        async with SessionLocal() as session:
            total = await session.scalar(
                select(func.count(func.distinct(User.telegram_id)))
            )

            recent_users = await session.scalars(
                select(User).order_by(User.id.desc()).limit(10)
            )

            users = recent_users.all()

        lines = [
            "👥 <b>USER MANAGEMENT</b>",
            "",
            f"Unique users: <b>{total or 0}</b>",
            f"Recent records: <b>{len(users)}</b>",
            "",
        ]

        for user in users:
            username = (
                f"@{user.username}"
                if user.username
                else "No username"
            )
            lines.append(
                f"• {user.first_name or 'Unknown'} — {username}"
            )

        lines.extend([
            "",
            "Use /users for the full user list.",
            "Use /user TELEGRAM_ID to look up a user.",
        ])

        await callback.message.answer(
            "\n".join(lines),
            reply_markup=admin_keyboard(),
        )
