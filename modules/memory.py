
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from sqlalchemy import select

from core.users import get_internal_user_id
from database.database import SessionLocal
from database.models import Memory


router = Router()


@router.message(Command("save"))
async def save_memory(message: Message):
    raw = message.text.partition(" ")[2].strip()

    if "|" not in raw:
        await message.answer(
            "Usage:\n/save Title | Your content"
        )
        return

    title, content = raw.split("|", maxsplit=1)
    title = title.strip()
    content = content.strip()

    if not title or not content:
        await message.answer(
            "Please provide both a title and content."
        )
        return

    if len(title) > 200:
        await message.answer("Title is too long. Maximum: 200 characters.")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        memory = Memory(
            user_id=user_id,
            title=title,
            content=content,
            category="general",
            tags=[],
        )

        session.add(memory)
        await session.commit()
        await session.refresh(memory)

    await message.answer(
        f"Memory saved successfully.\nID: {memory.id}\nTitle: {memory.title}"
    )


@router.message(Command("memories"))
async def list_memories(message: Message):
    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.scalars(
            select(Memory)
            .where(Memory.user_id == user_id)
            .order_by(Memory.id.desc())
            .limit(50)
        )

        memories = result.all()

    if not memories:
        await message.answer("Your memory is empty.")
        return

    lines = ["SAVED MEMORIES"]

    for memory in memories:
        lines.append(
            f"\nID: {memory.id}\n"
            f"Title: {memory.title}\n"
            f"Content: {memory.content[:250]}"
        )

    await message.answer("\n".join(lines))


@router.message(Command("search_memory"))
async def search_memory(message: Message):
    keyword = message.text.partition(" ")[2].strip()

    if not keyword:
        await message.answer(
            "Usage: /search_memory keyword"
        )
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.scalars(
            select(Memory)
            .where(
                Memory.user_id == user_id,
                Memory.content.ilike(f"%{keyword}%")
                | Memory.title.ilike(f"%{keyword}%")
            )
            .order_by(Memory.id.desc())
            .limit(20)
        )

        memories = result.all()

    if not memories:
        await message.answer("No matching memories found.")
        return

    lines = ["SEARCH RESULTS"]

    for memory in memories:
        lines.append(
            f"\nID: {memory.id}\n"
            f"Title: {memory.title}\n"
            f"Content: {memory.content[:250]}"
        )

    await message.answer("\n".join(lines))


@router.message(Command("delete_memory"))
async def delete_memory(message: Message):
    raw_id = message.text.partition(" ")[2].strip()

    if not raw_id.isdigit():
        await message.answer(
            "Usage: /delete_memory MEMORY_ID"
        )
        return

    memory_id = int(raw_id)
    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        memory = await session.scalar(
            select(Memory).where(
                Memory.id == memory_id,
                Memory.user_id == user_id
            )
        )

        if memory is None:
            await message.answer("Memory not found.")
            return

        await session.delete(memory)
        await session.commit()

    await message.answer("Memory deleted successfully.")


@router.message(Command("memory_help"))
async def memory_help(message: Message):
    await message.answer(
        "MEMORY COMMANDS\n\n"
        "/save Title | Content\n"
        "/memories\n"
        "/search_memory keyword\n"
        "/delete_memory ID\n"
        "/memory_help"
    )
