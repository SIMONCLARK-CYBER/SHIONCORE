from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, delete

from database.database import SessionLocal
from database.models import User, Memory

router = Router(name="memory")


async def get_user(session, message: Message):
    telegram_id = message.from_user.id

    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            telegram_id=telegram_id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        session.add(user)
        await session.flush()

    return user


@router.message(Command("save"))
async def save_memory(message: Message):
    content = message.text.partition(" ")[2].strip()

    if not content:
        await message.answer(
            "Usage:\n/save Your note"
        )
        return

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)

            memory = Memory(
                user_id=user.id,
                content=content,
                category="general",
            )
            session.add(memory)

    await message.answer("Memory saved successfully.")


@router.message(Command("memories"))
async def list_memories(message: Message):
    async with SessionLocal() as session:
        user = await get_user(session, message)

        result = await session.execute(
            select(Memory)
            .where(Memory.user_id == user.id)
            .order_by(Memory.created_at.desc())
            .limit(20)
        )

        memories = result.scalars().all()

    if not memories:
        await message.answer("Your memory is empty.")
        return

    lines = ["<b>Your memories</b>\n"]

    for item in memories:
        lines.append(
            f"<b>#{item.id}</b> — {item.content[:500]}"
        )

    await message.answer("\n".join(lines))


@router.message(Command("delete_memory"))
async def delete_memory(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer(
            "Usage:\n/delete_memory ID"
        )
        return

    memory_id = int(parts[1])

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)

            result = await session.execute(
                delete(Memory).where(
                    Memory.id == memory_id,
                    Memory.user_id == user.id,
                )
            )

    if result.rowcount:
        await message.answer("Memory deleted.")
    else:
        await message.answer("Memory not found.")


@router.message(Command("memory"))
async def memory_help(message: Message):
    await message.answer(
        "<b>MEMORY MODULE</b>\n\n"
        "/save text — Save a note\n"
        "/memories — Show saved notes\n"
        "/delete_memory ID — Delete a note"
    )