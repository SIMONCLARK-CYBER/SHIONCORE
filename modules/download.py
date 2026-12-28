from urllib.parse import urlparse

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router(name="download")


ALLOWED_SCHEMES = {"http", "https"}


@router.message(Command("download"))
async def download_help(message: Message):
    await message.answer(
        "<b>DOWNLOAD MODULE</b>\n\n"
        "Send a direct media URL to check its format.\n"
        "Only content that its source explicitly permits "
        "downloading is supported.\n\n"
        "DRM-protected, paywalled, or restricted content "
        "cannot be downloaded through this module."
    )


@router.message()
async def inspect_url(message: Message):
    if not message.text:
        return

    value = message.text.strip()

    if not value.startswith(("http://", "https://")):
        return

    try:
        parsed = urlparse(value)
    except ValueError:
        await message.answer("Invalid URL.")
        return

    if parsed.scheme not in ALLOWED_SCHEMES or not parsed.hostname:
        await message.answer("Invalid URL.")
        return

    await message.answer(
        "URL received.\n"
        f"Host: <code>{parsed.hostname}</code>\n\n"
        "Automatic downloading is not enabled yet. "
        "Only source-authorized direct media links can be processed."
    )