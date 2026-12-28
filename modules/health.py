from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings
from core.health import get_health_report

router = Router(name="health")


def format_health_report(report: dict) -> str:
    services = report["services"]
    system = report["system"]

    status_icon = "🟢" if report["status"] == "online" else "🟠"

    lines = [
        "⚙️ <b>SHION CORE — SYSTEM HEALTH</b>",
        "",
        f"Status: {status_icon} <b>{report['status'].upper()}</b>",
        "",
        "<b>Services</b>",
        f"Database: {services['database']}",
        f"Redis: {services['redis']}",
        "",
        "<b>System</b>",
    ]

    if system.get("status") == "error":
        lines.append("System metrics unavailable.")
    else:
        lines.extend([
            f"CPU: {system['cpu_percent']}%",
            f"RAM: {system['ram_percent']}%",
            f"Disk: {system['disk_percent']}%",
            f"Process RAM: {system['process_ram_mb']} MB",
            f"Uptime: {system['process_uptime_seconds']} sec",
        ])

    return "\n".join(lines)


@router.message(Command("health"))
async def health_command(message: Message):
    if message.from_user.id not in settings.admins:
        await message.answer("⛔ Access denied.")
        return

    report = await get_health_report()
    await message.answer(format_health_report(report))