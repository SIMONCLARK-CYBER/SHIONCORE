
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from sqlalchemy import select, delete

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

    title, content = raw.split("|", 1)
    title = title.strip()
    content = content.strip()

    if not title or not content:
        await message.answer("Title and content cannot be empty.")
        return

    if len(title) > 200:
        await message.answer("Title is too long. Maximum: 200 characters.")
        return

    async with SessionLocal() as session:
        memory = Memory(
            user_id=message.from_user.id,
            title=title,
            content=content,
            category="general",
            tags=[],
        )

        session.add(memory)
        await session.commit()
        await session.refresh(memory)

        memory_id = memory.id

    await message.answer(
        f"Memory saved successfully.\nID: {memory_id}\nTitle: {title}"
    )


@router.message(Command("memories"))
async def show_memories(message: Message):
    async with SessionLocal() as session:
        result = await session.scalars(
            select(Memory)
            .where(Memory.user_id == message.from_user.id)
            .order_by(Memory.id.desc())
            .limit(30)
        )
        memories = result.all()

    if not memories:
        await message.answer("You have no saved memories.")
        return

    lines = ["<b>YOUR MEMORIES</b>"]

    for memory in memories:
        lines.append(
            f"\n<b>ID:</b> {memory.id}\n"
            f"<b>Title:</b> {memory.title}\n"
            f"<b>Content:</b> {memory.content[:250]}"
        )

    await message.answer("\n".join(lines))


@router.message(Command("search_memory"))
async def search_memory(message: Message):
    keyword = message.text.partition(" ")[2].strip()

    if not keyword:
        await message.answer("Usage: /search_memory keyword")
        return

    async with SessionLocal() as session:
        result = await session.scalars(
            select(Memory)
            .where(
                Memory.user_id == message.from_user.id,
                (
                    Memory.title.ilike(f"%{keyword}%")
                    | Memory.content.ilike(f"%{keyword}%")
                ),
            )
            .order_by(Memory.id.desc())
            .limit(20)
        )
        memories = result.all()

    if not memories:
        await message.answer("No matching memories found.")
        return

    lines = ["<b>SEARCH RESULTS</b>"]

    for memory in memories:
        lines.append(
            f"\nID: {memory.id}\n"
            f"Title: {memory.title}\n"
            f"Content: {memory.content[:250]}"
        )

    await message.answer("\n".join(lines))


@router.message(Command("delete_memory"))
async def delete_memory(message: Message):
    value = message.text.partition(" ")[2].strip()

    if not value.isdigit():
        await message.answer("Usage: /delete_memory MemoryID")
        return

    memory_id = int(value)

    async with SessionLocal() as session:
        result = await session.execute(
            delete(Memory).where(
                Memory.id == memory_id,
                Memory.user_id == message.from_user.id,
            )
        )

        await session.commit()

        deleted = result.rowcount

    if deleted:
        await message.answer("Memory deleted successfully.")
    else:
        await message.answer("Memory not found.")


@router.message(Command("memory_help"))
async def memory_help(message: Message):
    await message.answer(
        "<b>MEMORY COMMANDS</b>\n\n"
        "/save Title | Content\n"
        "/memories\n"
        "/search_memory keyword\n"
        "/delete_memory ID"
    )
