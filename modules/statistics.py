from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings
from core.statistics import get_system_statistics

router = Router(name="statistics")


@router.message(Command("stats"))
async def statistics_command(message: Message):
    if message.from_user.id not in settings.admins:
        await message.answer("⛔ Access denied.")
        return

    try:
        stats = await get_system_statistics()

        text = (
            "📊 <b>SHION CORE — STATISTICS</b>\n\n"
            f"👥 Users: <b>{stats['users']}</b>\n"
            f"🧠 Memories: <b>{stats['memories']}</b>\n"
            f"🔄 Workflows: <b>{stats['workflows']}</b>\n"
            f"🟢 Active workflows: <b>{stats['active_workflows']}</b>\n"
            f"🕸 Graph nodes: <b>{stats['graph_nodes']}</b>\n"
            f"🔐 Vault items: <b>{stats['vault_items']}</b>\n"
            f"📡 Radar alerts: <b>{stats['radar_alerts']}</b>\n"
            f"🧪 Lab records: <b>{stats['lab_records']}</b>"
        )

        await message.answer(text)

    except Exception:
        await message.answer("⚠️ Unable to load statistics.")