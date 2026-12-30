
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal


router = Router(name="task_queue")


async def ensure_table():
    async with SessionLocal() as session:
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS shion_tasks (
                id BIGSERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'pending',
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                completed_at TIMESTAMPTZ NULL
            )
        """))
        await session.commit()


def is_admin(message: Message) -> bool:
    return (
        message.from_user is not None
        and message.from_user.id in settings.admins
    )


@router.message(Command("task_add"))
async def task_add(message: Message):
    if not is_admin(message):
        return

    title = message.text.partition(" ")[2].strip()

    if not title:
        await message.answer(
            "Usage: /task_add Your task title"
        )
        return

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                INSERT INTO shion_tasks (title)
                VALUES (:title)
                RETURNING id
            """),
            {"title": title},
        )
        task_id = result.scalar_one()
        await session.commit()

    await message.answer(f"Task #{task_id} created.")


@router.message(Command("task_list"))
async def task_list(message: Message):
    if not is_admin(message):
        return

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                SELECT id, title, status, created_at
                FROM shion_tasks
                ORDER BY id DESC
                LIMIT 30
            """)
        )
        tasks = result.mappings().all()

    if not tasks:
        await message.answer("No tasks found.")
        return

    lines = ["SHION CORE TASK QUEUE", ""]

    for task in tasks:
        symbol = "✓" if task["status"] == "done" else "○"
        lines.append(
            f"{symbol} #{task['id']} — {task['title']}"
        )

    await message.answer("\n".join(lines))


@router.message(Command("task_done"))
async def task_done(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /task_done TASK_ID")
        return

    task_id = int(parts[1])
    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_tasks
                SET status = 'done',
                    completed_at = :completed_at
                WHERE id = :task_id
                RETURNING id
            """),
            {
                "task_id": task_id,
                "completed_at": datetime.now(timezone.utc),
            },
        )
        updated = result.scalar_one_or_none()
        await session.commit()

    if updated is None:
        await message.answer("Task not found.")
        return

    await message.answer(f"Task #{task_id} completed.")


@router.message(Command("task_delete"))
async def task_delete(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /task_delete TASK_ID")
        return

    task_id = int(parts[1])
    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                DELETE FROM shion_tasks
                WHERE id = :task_id
                RETURNING id
            """),
            {"task_id": task_id},
        )
        deleted = result.scalar_one_or_none()
        await session.commit()

    if deleted is None:
        await message.answer("Task not found.")
        return

    await message.answer(f"Task #{task_id} deleted.")
