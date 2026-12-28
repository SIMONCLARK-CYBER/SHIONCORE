
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()


@router.message(Command("lab"))
async def lab(message: Message):
    await message.answer(
        "SHION LAB\n\n"
        "Available commands:\n"
        "/hash TEXT - Generate SHA256 hash\n"
        "/analyze TEXT - Analyze text"
    )


@router.message(Command("hash"))
async def hash_text(message: Message):
    import hashlib

    content = message.text.partition(" ")[2].strip()

    if not content:
        await message.answer("Usage: /hash TEXT")
        return

    result = hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()

    await message.answer(f"SHA256:\n{result}")


@router.message(Command("analyze"))
async def analyze(message: Message):
    content = message.text.partition(" ")[2].strip()

    if not content:
        await message.answer("Usage: /analyze TEXT")
        return

    await message.answer(
        f"Characters: {len(content)}\n"
        f"Words: {len(content.split())}\n"
        f"Lines: {len(content.splitlines())}"
    )
