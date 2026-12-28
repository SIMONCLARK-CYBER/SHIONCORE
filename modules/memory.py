
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, delete, or_

from database.database import SessionLocal
from database.models import User, Memory
from core.redis import cache_get, cache_set, cache_delete

router = Router(name="memory")


async def get_user(session, message):
    result = await session.execute(
        select(User).where(User.telegram_id == message.from_user.id)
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


@router.message(Command("save"))
async def save_memory(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) < 3:
        await message.answer("Usage: /save title | content")
        return

    title, content = [part.strip() for part in parts[1].split("|", 1)] if "|" in parts[1] else (parts[1], parts[2])

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)
            item = Memory(
                user_id=user.id,
                title=title[:200],
                content=content,
            )
            session.add(item)

    await cache_delete(f"memories:{message.from_user.id}")
    await message.answer("Memory saved.")


@router.message(Command("memories"))
async def list_memories(message: Message):
    key = f"memories:{message.from_user.id}"

    try:
        cached = await cache_get(key)
    except Exception:
        cached = None

    if cached is not None:
        await message.answer(cached)
        return

    async with SessionLocal() as session:
        user = await get_user(session, message)
        result = await session.execute(
            select(Memory)
            .where(Memory.user_id == user.id)
            .order_by(Memory.id.desc())
            .limit(20)
        )
        items = result.scalars().all()

    if not items:
        await message.answer("Memory is empty.")
        return

    lines = ["<b>YOUR MEMORIES</b>\n"]
    for item in items:
        lines.append(f"#{item.id} — <b>{item.title}</b>\n{item.content[:300]}")

    output = "\n\n".join(lines)

    try:
        await cache_set(key, output, ttl=120)
    except Exception:
        pass

    await message.answer(output)


@router.message(Command("memory_search"))
async def search_memory(message: Message):
    query = message.text.partition(" ")[2].strip()

    if not query:
        await message.answer("Usage: /memory_search keyword")
        return

    async with SessionLocal() as session:
        user = await get_user(session, message)
        result = await session.execute(
            select(Memory).where(
                Memory.user_id == user.id,
                or_(
                    Memory.title.ilike(f"%{query}%"),
                    Memory.content.ilike(f"%{query}%"),
                ),
            ).order_by(Memory.id.desc()).limit(20)
        )
        items = result.scalars().all()

    if not items:
        await message.answer("No matching memories found.")
        return

    lines = ["<b>SEARCH RESULTS</b>\n"]
    for item in items:
        lines.append(f"#{item.id} — <b>{item.title}</b>\n{item.content[:300]}")

    await message.answer("\n\n".join(lines))


@router.message(Command("delete_memory"))
async def delete_memory(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /delete_memory ID")
        return

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)
            result = await session.execute(
                delete(Memory).where(
                    Memory.id == int(parts[1]),
                    Memory.user_id == user.id,
                )
            )

    await cache_delete(f"memories:{message.from_user.id}")
    await message.answer(
        "Memory deleted." if result.rowcount else "Memory not found."
    )


@router.message(Command("memory"))
async def memory_help(message: Message):
    await message.answer(
        "<b>MEMORY MODULE</b>\n\n"
        "/save title | content — Save a note\n"
        "/memories — Show latest notes\n"
        "/memory_search keyword — Search notes\n"
        "/delete_memory ID — Delete a note"
    )
