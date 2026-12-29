import os
import time
import platform
import sys

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings

router = Router(name="runtime_monitor")

START_TIME = time.time()


def format_uptime(seconds: int) -> str:
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)

    return (
        f"{days}d {hours}h {minutes}m {seconds}s"
    )


@router.message(Command("runtime"))
async def runtime_command(message: Message):
    if not message.from_user:
        return

    if message.from_user.id not in settings.admins:
        return

    uptime = int(time.time() - START_TIME)

    report = (
        "SHION CORE RUNTIME\n\n"
        f"Status: RUNNING\n"
        f"Uptime: {format_uptime(uptime)}\n"
        f"Process ID: {os.getpid()}\n"
        f"Python: {platform.python_version()}\n"
        f"Platform: {platform.system()}\n"
        f"Executable: {sys.executable.split('/')[-1]}\n"
    )

    await message.answer(report)
