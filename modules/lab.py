import hashlib
import json
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from database.database import SessionLocal
from database.models import User, LabRecord

router = Router(name="lab")


async def get_user(session, message):
    result = await session.execute(
        select(User).where(
            User.telegram_id == message.from_user.id
        )
    )
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        session.add(user)
        await session.flush()

    return user


async def save_record(message, operation, input_data, result_text):
    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)

            session.add(
                LabRecord(
                    user_id=user.id,
                    operation=operation,
                    input_data=input_data,
                    result=result_text,
                )
            )


@router.message(Command("hash"))
async def make_hash(message: Message):
    value = message.text.partition(" ")[2].strip()

    if not value:
        await message.answer("Usage: /hash Your text")
        return

    result = hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()

    await save_record(message, "sha256", value, result)

    await message.answer(
        f"<b>SHA-256</b>\n<code>{result}</code>"
    )


@router.message(Command("analyze"))
async def analyze_text(message: Message):
    value = message.text.partition(" ")[2].strip()

    if not value:
        await message.answer("Usage: /analyze Your text")
        return

    words = value.split()

    result = {
        "characters": len(value),
        "words": len(words),
        "lines": len(value.splitlines()),
        "unique_words": len(set(words)),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    output = json.dumps(result, indent=2)

    await save_record(message, "text_analysis", value, output)

    await message.answer(
        f"<b>TEXT ANALYSIS</b>\n<pre>{output}</pre>"
    )


@router.message(Command("lab"))
async def lab_help(message: Message):
    await message.answer(
        "<b>LAB MODULE</b>\n\n"
        "/hash text — Generate SHA-256\n"
        "/analyze text — Analyze text"
    )