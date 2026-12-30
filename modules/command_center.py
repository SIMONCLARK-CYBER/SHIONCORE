
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from app.config import settings


router = Router(name="command_center")


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


def main_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📊 System Monitoring",
                    callback_data="shion:cc:monitoring",
                )
            ],
            [
                InlineKeyboardButton(
                    text="👥 User Management",
                    callback_data="shion:cc:users",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⚙️ Workflow Management",
                    callback_data="shion:cc:workflows",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🛡 Security & Plugins",
                    callback_data="shion:cc:security",
                )
            ],
            [
                InlineKeyboardButton(
                    text="📦 Backup & Analytics",
                    callback_data="shion:cc:data",
                )
            ],
        ]
    )


def section_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⬅️ Back to Command Center",
                    callback_data="shion:cc:home",
                )
            ]
        ]
    )


SECTIONS = {
    "monitoring": (
        "📊 <b>SYSTEM MONITORING</b>\n\n"
        "/admin_overview — Complete system overview\n"
        "/system_status — Service status\n"
        "/db_status — PostgreSQL status\n"
        "/redis_status — Redis status\n"
        "/runtime — Runtime information\n"
        "/errors — Recent application errors\n"
        "/admin_errors — Dashboard error history\n"
        "/admin_errors_clear — Clear captured errors"
    ),
    "users": (
        "👥 <b>USER MANAGEMENT</b>\n\n"
        "/users — User statistics and list\n"
        "/user_lookup — Search for a user\n"
        "/user_block — Block a user\n"
        "/user_unblock — Unblock a user\n"
        "/analytics_users — User analytics"
    ),
    "workflows": (
        "⚙️ <b>WORKFLOW MANAGEMENT</b>\n\n"
        "/workflow_create — Create a workflow\n"
        "/workflow_add_message — Add a message step\n"
        "/workflow_steps — View workflow steps\n"
        "/workflow_enable — Enable a workflow\n"
        "/workflow_run — Run a workflow\n"
        "/workflow_export — Export a workflow\n"
        "/workflow_import — Import a workflow\n"
        "/workflow_status — View workflow status"
    ),
    "security": (
        "🛡 <b>SECURITY & PLUGINS</b>\n\n"
        "/security_status — Security configuration\n"
        "/security_check — Run security checks\n"
        "/security_events — View security events\n"
        "/plugins — List registered plugins\n"
        "/plugin_add — Register a plugin\n"
        "/plugin_enable — Enable a plugin\n"
        "/plugin_disable — Disable a plugin\n"
        "/plugin_remove — Remove a plugin\n"
        "/reaction_panel — Smart Reactions settings"
    ),
    "data": (
        "📦 <b>BACKUP & ANALYTICS</b>\n\n"
        "/backup — Create a data backup\n"
        "/backup_list — List available backups\n"
        "/analytics — View system analytics\n"
        "/notification_center — Notification management"
    ),
}


@router.message(Command("command_center"))
async def command_center(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    await message.answer(
        "🛡 <b>SHION CORE — COMMAND CENTER</b>\n\n"
        "Select a management category:",
        reply_markup=main_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("shion:cc:"))
async def command_center_callback(callback: CallbackQuery):
    if not callback.from_user or not is_admin(callback.from_user.id):
        await callback.answer("Access denied.", show_alert=True)
        return

    action = callback.data.split(":")[-1]

    if action == "home":
        await callback.message.edit_text(
            "🛡 <b>SHION CORE — COMMAND CENTER</b>\n\n"
            "Select a management category:",
            reply_markup=main_keyboard(),
            parse_mode="HTML",
        )

    elif action in SECTIONS:
        await callback.message.edit_text(
            SECTIONS[action],
            reply_markup=section_keyboard(),
            parse_mode="HTML",
        )

    else:
        await callback.answer("Unknown section.", show_alert=True)
        return

    await callback.answer()
