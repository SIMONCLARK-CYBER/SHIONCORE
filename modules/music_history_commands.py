
import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from modules.music_history import get_download_history


router = Router(name="music_history_commands")
logger = logging.getLogger("SHION_CORE.music_history_commands")


@router.message(Command("music_history"))
async def music_history_command(message: Message):
    user_id = message.from_user.id

    try:
        records = await get_download_history(user_id, limit=15)

        if not records:
            await message.answer("Your download history is empty.")
            return

        lines = ["🎵 **SHION CORE — DOWNLOAD HISTORY**\n"]

        for index, item in enumerate(records, start=1):
            date = (
                item.created_at.strftime("%Y-%m-%d %H:%M")
                if item.created_at
                else "Unknown date"
            )

            lines.append(
                f"{index}. **{item.title}**\n"
                f"Artist: {item.artist}\n"
                f"Source: {item.source}\n"
                f"Date: {date}"
            )

        await message.answer(
            "\n\n".join(lines),
            parse_mode="Markdown",
        )

    except Exception:
        logger.exception("Music history command failed")
        await message.answer("Could not load download history.")
