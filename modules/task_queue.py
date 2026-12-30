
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
                priority INTEGER NOT NULL DEFAULT 3,
                attempts INTEGER NOT NULL DEFAULT 0,
                last_error TEXT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                completed_at TIMESTAMPTZ NULL
            )
        """))

        # Upgrade existing installations safely.
        await session.execute(text("""
            ALTER TABLE shion_tasks
            ADD COLUMN IF NOT EXISTS priority INTEGER NOT NULL DEFAULT 3
        """))

        await session.execute(text("""
            ALTER TABLE shion_tasks
            ADD COLUMN IF NOT EXISTS attempts INTEGER NOT NULL DEFAULT 0
        """))

        await session.execute(text("""
            ALTER TABLE shion_tasks
            ADD COLUMN IF NOT EXISTS last_error TEXT NULL
        """))

        await session.execute(text("""
            ALTER TABLE shion_tasks
            ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ
            NOT NULL DEFAULT NOW()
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

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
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
            {"title": parts[1].strip()},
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
        result = await session.execute(text("""
            SELECT id, title, status, priority, attempts
            FROM shion_tasks
            ORDER BY
                CASE status
                    WHEN 'pending' THEN 0
                    WHEN 'running' THEN 1
                    WHEN 'failed' THEN 2
                    ELSE 3
                END,
                priority ASC,
                id DESC
            LIMIT 30
        """))
        tasks = result.mappings().all()

    if not tasks:
        await message.answer("No tasks found.")
        return

    lines = ["SHION CORE TASK QUEUE", ""]

    for task in tasks:
        lines.append(
            f"#{task['id']} | {task['status'].upper()}\n"
            f"Title: {task['title']}\n"
            f"Priority: {task['priority']} | "
            f"Attempts: {task['attempts']}"
        )

    await message.answer("\n\n".join(lines))


@router.message(Command("task_priority"))
async def task_priority(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split()

    if (
        len(parts) != 3
        or not parts[1].isdigit()
        or not parts[2].isdigit()
        or not 1 <= int(parts[2]) <= 5
    ):
        await message.answer(
            "Usage: /task_priority TASK_ID PRIORITY\n"
            "Priority: 1 (highest) to 5 (lowest)"
        )
        return

    task_id = int(parts[1])
    priority = int(parts[2])

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_tasks
                SET priority = :priority,
                    updated_at = NOW()
                WHERE id = :task_id
                  AND status = 'pending'
                RETURNING id
            """),
            {
                "task_id": task_id,
                "priority": priority,
            },
        )
        updated = result.scalar_one_or_none()
        await session.commit()

    if updated is None:
        await message.answer(
            "Pending task not found. Only pending tasks can be reprioritized."
        )
        return

    await message.answer(
        f"Priority of task #{task_id} set to {priority}."
    )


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
                    completed_at = NOW(),
                    updated_at = NOW(),
                    last_error = NULL
                WHERE id = :task_id
                  AND status IN ('pending', 'failed')
                RETURNING id
            """),
            {"task_id": task_id},
        )
        updated = result.scalar_one_or_none()
        await session.commit()

    if updated is None:
        await message.answer("Task not found or cannot be completed.")
        return

    await message.answer(f"Task #{task_id} marked as done.")


@router.message(Command("task_retry"))
async def task_retry(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /task_retry TASK_ID")
        return

    task_id = int(parts[1])
    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_tasks
                SET status = 'pending',
                    attempts = attempts + 1,
                    last_error = NULL,
                    updated_at = NOW(),
                    completed_at = NULL
                WHERE id = :task_id
                  AND status = 'failed'
                RETURNING id
            """),
            {"task_id": task_id},
        )
        updated = result.scalar_one_or_none()
        await session.commit()

    if updated is None:
        await message.answer("Failed task not found.")
        return

    await message.answer(
        f"Task #{task_id} returned to pending queue."
    )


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
                  AND status != 'running'
                RETURNING id
            """),
            {"task_id": task_id},
        )
        deleted = result.scalar_one_or_none()
        await session.commit()

    if deleted is None:
        await message.answer(
            "Task not found or currently running."
        )
        return

    await message.answer(f"Task #{task_id} deleted.")


@router.message(Command("task_stats"))
async def task_stats(message: Message):
    if not is_admin(message):
        return

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(text("""
            SELECT
                COUNT(*) AS total,
                COUNT(*) FILTER (WHERE status = 'pending') AS pending,
                COUNT(*) FILTER (WHERE status = 'running') AS running,
                COUNT(*) FILTER (WHERE status = 'done') AS done,
                COUNT(*) FILTER (WHERE status = 'failed') AS failed
            FROM shion_tasks
        """))
        stats = result.mappings().one()

    await message.answer(
        "SHION TASK STATISTICS\n\n"
        f"Total: {stats['total']}\n"
        f"Pending: {stats['pending']}\n"
        f"Running: {stats['running']}\n"
        f"Done: {stats['done']}\n"
        f"Failed: {stats['failed']}"
    )
