
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, desc

from database.database import SessionLocal
from database.models import User, Memory

router = Router()


@router.message(Command("save"))
async def save_memory(message: Message):
    content = message.text.partition(" ")[2].strip()

    if not content:
        await message.answer("Usage: /save your note")
        return

    async with SessionLocal() as session:
        result = await session.execute(
            select(User).where(
                User.telegram_id == message.from_user.id
            )
        )
        user = result.scalar_one_or_none()

        if user is None:
            user = User(
                telegram_id=message.from_user.id,
                username=message.from_user.username
            )
            session.add(user)
            await session.flush()

        session.add(Memory(user_id=user.id, content=content))
        await session.commit()

    await message.answer("Memory saved successfully.")


@router.message(Command("memories"))
async def get_memories(message: Message):
    async with SessionLocal() as session:
        result = await session.execute(
            select(User).where(
                User.telegram_id == message.from_user.id
            )
        )
        user = result.scalar_one_or_none()

        if user is None:
            await message.answer("No memories found.")
            return

        result = await session.execute(
            select(Memory)
            .where(Memory.user_id == user.id)
            .order_by(desc(Memory.created_at))
            .limit(20)
        )
        memories = result.scalars().all()

    if not memories:
        await message.answer("Your memory is empty.")
        return

    output = "\n\n".join(
        f"{i}. {item.content}"
        for i, item in enumerate(memories, 1)
    )
    await message.answer("YOUR MEMORIES\n\n" + output)


@router.message(Command("delete_memory"))
async def delete_memory(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /delete_memory ID")
        return

    memory_id = int(parts[1])

    async with SessionLocal() as session:
        result = await session.execute(
            select(User).where(
                User.telegram_id == message.from_user.id
            )
        )
        user = result.scalar_one_or_none()

        if user is None:
            await message.answer("Memory not found.")
            return

        result = await session.execute(
            select(Memory).where(
                Memory.id == memory_id,
                Memory.user_id == user.id
            )
        )
        memory = result.scalar_one_or_none()

        if memory is None:
            await message.answer("Memory not found.")
            return

        await session.delete(memory)
        await session.commit()

    await message.answer("Memory deleted.")
