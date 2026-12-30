
import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal


router = Router(name="task_monitoring")
logger = logging.getLogger("SHION_CORE.task_monitoring")


def is_admin(message: Message) -> bool:
    return bool(
        message.from_user
        and message.from_user.id in settings.admins
    )


@router.message(Command("task_monitor"))
async def task_monitor_handler(message: Message):
    if not is_admin(message):
        return

    try:
        async with SessionLocal() as session:
            result = await session.execute(text("""
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (
                        WHERE status = 'pending'
                    ) AS pending,
                    COUNT(*) FILTER (
                        WHERE status = 'running'
                    ) AS running,
                    COUNT(*) FILTER (
                        WHERE status = 'done'
                    ) AS done,
                    COUNT(*) FILTER (
                        WHERE status = 'failed'
                    ) AS failed,
                    MIN(created_at) FILTER (
                        WHERE status = 'pending'
                    ) AS oldest_pending
                FROM shion_tasks
            """))

            stats = result.mappings().one()

            recent_result = await session.execute(text("""
                SELECT id, title, status, attempts, updated_at
                FROM shion_tasks
                ORDER BY updated_at DESC
                LIMIT 5
            """))

            recent = recent_result.mappings().all()

        oldest = stats["oldest_pending"]

        if oldest:
            oldest_text = oldest.strftime("%Y-%m-%d %H:%M:%S UTC")
        else:
            oldest_text = "None"

        lines = [
            "SHION CORE — TASK MONITOR",
            "",
            f"Total tasks: {stats['total']}",
            f"Pending: {stats['pending']}",
            f"Running: {stats['running']}",
            f"Completed: {stats['done']}",
            f"Failed: {stats['failed']}",
            "",
            f"Oldest pending task: {oldest_text}",
            "",
            "RECENT ACTIVITY",
        ]

        if recent:
            for task in recent:
                lines.append(
                    f"#{task['id']} | {task['status'].upper()}\n"
                    f"{task['title'][:60]}\n"
                    f"Attempts: {task['attempts']}"
                )
        else:
            lines.append("No tasks found.")

        await message.answer("\n\n".join(lines))

    except Exception:
        logger.exception("Task monitor failed")
        await message.answer(
            "Task monitoring is temporarily unavailable."
        )


@router.message(Command("task_failed"))
async def task_failed_handler(message: Message):
    if not is_admin(message):
        return

    try:
        async with SessionLocal() as session:
            result = await session.execute(text("""
                SELECT
                    id,
                    title,
                    attempts,
                    max_attempts,
                    last_error,
                    updated_at
                FROM shion_tasks
                WHERE status = 'failed'
                ORDER BY updated_at DESC
                LIMIT 15
            """))

            rows = result.mappings().all()

        if not rows:
            await message.answer("No failed tasks found.")
            return

        lines = ["FAILED TASKS"]

        for task in rows:
            error = task["last_error"] or "No error details"

            lines.append(
                f"Task #{task['id']}\n"
                f"Title: {task['title'][:70]}\n"
                f"Attempts: {task['attempts']}/{task['max_attempts']}\n"
                f"Error: {error[:250]}"
            )

        await message.answer("\n\n".join(lines))

    except Exception:
        logger.exception("Failed task lookup failed")
        await message.answer(
            "Failed task report is temporarily unavailable."
        )
