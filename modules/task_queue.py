
import asyncio
import json
import logging

from aiogram import Router, Bot
from aiogram.filters import Command
from aiogram.types import Message

from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal


router = Router(name="task_queue")
logger = logging.getLogger("SHION_CORE.task_queue")

WORKER_POLL_INTERVAL = 2
MAX_ATTEMPTS = 3

worker_task = None
worker_stopping = False


def is_admin(message: Message) -> bool:
    return (
        message.from_user is not None
        and message.from_user.id in settings.admins
    )


async def ensure_table():
    async with SessionLocal() as session:
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS shion_tasks (
                id BIGSERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'pending',
                priority INTEGER NOT NULL DEFAULT 3,
                attempts INTEGER NOT NULL DEFAULT 0,
                max_attempts INTEGER NOT NULL DEFAULT 3,
                task_type VARCHAR(50) NOT NULL DEFAULT 'manual',
                payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                last_error TEXT,
                available_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                completed_at TIMESTAMPTZ
            )
        """))

        migrations = [
            "ALTER TABLE shion_tasks ADD COLUMN IF NOT EXISTS priority INTEGER NOT NULL DEFAULT 3",
            "ALTER TABLE shion_tasks ADD COLUMN IF NOT EXISTS attempts INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE shion_tasks ADD COLUMN IF NOT EXISTS max_attempts INTEGER NOT NULL DEFAULT 3",
            "ALTER TABLE shion_tasks ADD COLUMN IF NOT EXISTS task_type VARCHAR(50) NOT NULL DEFAULT 'manual'",
            "ALTER TABLE shion_tasks ADD COLUMN IF NOT EXISTS payload JSONB NOT NULL DEFAULT '{}'::jsonb",
            "ALTER TABLE shion_tasks ADD COLUMN IF NOT EXISTS last_error TEXT",
            "ALTER TABLE shion_tasks ADD COLUMN IF NOT EXISTS available_at TIMESTAMPTZ NOT NULL DEFAULT NOW()",
            "ALTER TABLE shion_tasks ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()",
            "ALTER TABLE shion_tasks ADD COLUMN IF NOT EXISTS completed_at TIMESTAMPTZ",
        ]

        for migration in migrations:
            await session.execute(text(migration))

        await session.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_shion_tasks_queue
            ON shion_tasks (status, priority, available_at, id)
        """))

        await session.commit()


async def add_task(
    title: str,
    task_type: str = "manual",
    payload: dict | None = None,
    priority: int = 3,
):
    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                INSERT INTO shion_tasks (
                    title,
                    task_type,
                    payload,
                    priority,
                    max_attempts
                )
                VALUES (
                    :title,
                    :task_type,
                    CAST(:payload AS JSONB),
                    :priority,
                    :max_attempts
                )
                RETURNING id
            """),
            {
                "title": title,
                "task_type": task_type,
                "payload": json.dumps(payload or {}),
                "priority": priority,
                "max_attempts": MAX_ATTEMPTS,
            },
        )

        task_id = result.scalar_one()
        await session.commit()

    return task_id


async def claim_task():
    async with SessionLocal() as session:
        result = await session.execute(text("""
            UPDATE shion_tasks
            SET
                status = 'running',
                attempts = attempts + 1,
                updated_at = NOW()
            WHERE id = (
                SELECT id
                FROM shion_tasks
                WHERE status = 'pending'
                  AND task_type = 'send_message'
                  AND available_at <= NOW()
                ORDER BY priority ASC, id ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING id, title, payload, attempts, max_attempts
        """))

        task = result.mappings().first()
        await session.commit()

        return dict(task) if task else None


async def complete_task(task_id: int):
    async with SessionLocal() as session:
        await session.execute(
            text("""
                UPDATE shion_tasks
                SET status = 'done',
                    completed_at = NOW(),
                    updated_at = NOW(),
                    last_error = NULL
                WHERE id = :task_id
                  AND status = 'running'
            """),
            {"task_id": task_id},
        )
        await session.commit()


async def fail_task(task: dict, error: Exception):
    attempts = task["attempts"]
    max_attempts = task["max_attempts"]

    async with SessionLocal() as session:
        if attempts >= max_attempts:
            await session.execute(
                text("""
                    UPDATE shion_tasks
                    SET status = 'failed',
                        last_error = :error,
                        updated_at = NOW()
                    WHERE id = :task_id
                      AND status = 'running'
                """),
                {
                    "task_id": task["id"],
                    "error": str(error)[:2000],
                },
            )
        else:
            delay = min(60 * (2 ** (attempts - 1)), 900)

            await session.execute(
                text("""
                    UPDATE shion_tasks
                    SET status = 'pending',
                        available_at = NOW() + make_interval(secs => :delay),
                        last_error = :error,
                        updated_at = NOW()
                    WHERE id = :task_id
                      AND status = 'running'
                """),
                {
                    "task_id": task["id"],
                    "error": str(error)[:2000],
                    "delay": delay,
                },
            )

        await session.commit()


async def recover_stale_tasks():
    async with SessionLocal() as session:
        await session.execute(text("""
            UPDATE shion_tasks
            SET
                status = CASE
                    WHEN attempts >= max_attempts THEN 'failed'
                    ELSE 'pending'
                END,
                available_at = NOW(),
                updated_at = NOW(),
                last_error = COALESCE(
                    last_error,
                    'Worker lease expired'
                )
            WHERE status = 'running'
              AND updated_at < NOW() - INTERVAL '5 minutes'
        """))
        await session.commit()


async def execute_task(bot: Bot, task: dict):
    payload = task["payload"] or {}

    if not isinstance(payload, dict):
        raise ValueError("Invalid task payload")

    chat_id = payload.get("chat_id")
    message_text = payload.get("message")

    if not isinstance(chat_id, int):
        raise ValueError("Invalid chat ID")

    if not isinstance(message_text, str) or not message_text.strip():
        raise ValueError("Message is empty")

    await bot.send_message(
        chat_id=chat_id,
        text=message_text,
    )


async def process_task(bot: Bot, task: dict):
    try:
        await execute_task(bot, task)
        await complete_task(task["id"])

        logger.info("Task %s completed", task["id"])

    except asyncio.CancelledError:
        raise

    except Exception as error:
        logger.exception("Task %s failed", task["id"])
        await fail_task(task, error)


async def worker_loop(bot: Bot):
    global worker_stopping

    logger.info("Task Worker started")

    await recover_stale_tasks()

    while not worker_stopping:
        try:
            task = await claim_task()

            if task is None:
                await asyncio.sleep(WORKER_POLL_INTERVAL)
                continue

            await process_task(bot, task)

        except asyncio.CancelledError:
            break

        except Exception:
            logger.exception("Worker loop error")
            await asyncio.sleep(5)

    logger.info("Task Worker stopped")


async def start_task_worker(bot: Bot):
    global worker_task, worker_stopping

    await ensure_table()

    if worker_task is not None and not worker_task.done():
        return

    worker_stopping = False
    worker_task = asyncio.create_task(
        worker_loop(bot),
        name="shion-task-worker",
    )

    logger.info("Task Worker initialized")


async def stop_task_worker():
    global worker_task, worker_stopping

    worker_stopping = True

    if worker_task is not None:
        worker_task.cancel()

        try:
            await worker_task
        except asyncio.CancelledError:
            pass

        worker_task = None

    logger.info("Task Worker shutdown completed")


@router.message(Command("task_add"))
async def task_add(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].strip():
        await message.answer("Usage: /task_add TASK_TITLE")
        return

    task_id = await add_task(parts[1].strip())

    await message.answer(f"Manual task #{task_id} created.")


@router.message(Command("task_add_message"))
async def task_add_message(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].strip():
        await message.answer(
            "Usage:\n/task_add_message Your message"
        )
        return

    body = parts[1].strip()

    task_id = await add_task(
        title=f"Send message to chat {message.chat.id}",
        task_type="send_message",
        payload={
            "chat_id": message.chat.id,
            "message": body,
        },
    )

    await message.answer(
        f"Message task #{task_id} queued.\n"
        "Worker will send it automatically."
    )


@router.message(Command("task_list"))
async def task_list(message: Message):
    if not is_admin(message):
        return

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(text("""
            SELECT id, title, status, priority,
                   attempts, max_attempts, task_type, last_error
            FROM shion_tasks
            ORDER BY priority ASC, id DESC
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
            f"Type: {task['task_type']}\n"
            f"Priority: {task['priority']}\n"
            f"Attempts: {task['attempts']}/{task['max_attempts']}"
        )

        if task["last_error"]:
            lines.append(f"Error: {task['last_error'][:300]}")

        lines.append("")

    await message.answer("\n".join(lines))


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
            "Priority: 1 highest, 5 lowest"
        )
        return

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
                "task_id": int(parts[1]),
                "priority": int(parts[2]),
            },
        )

        updated = result.scalar_one_or_none()
        await session.commit()

    if updated is None:
        await message.answer("Pending task not found.")
        return

    await message.answer(
        f"Priority of task #{updated} set to {int(parts[2])}."
    )


@router.message(Command("task_done"))
async def task_done(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /task_done TASK_ID")
        return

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
            {"task_id": int(parts[1])},
        )

        updated = result.scalar_one_or_none()
        await session.commit()

    if updated is None:
        await message.answer("Task not found or cannot be completed.")
        return

    await message.answer(f"Task #{updated} marked as done.")


@router.message(Command("task_retry"))
async def task_retry(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /task_retry TASK_ID")
        return

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_tasks
                SET status = 'pending',
                    attempts = 0,
                    available_at = NOW(),
                    last_error = NULL,
                    completed_at = NULL,
                    updated_at = NOW()
                WHERE id = :task_id
                  AND status = 'failed'
                  AND task_type = 'send_message'
                RETURNING id
            """),
            {"task_id": int(parts[1])},
        )

        updated = result.scalar_one_or_none()
        await session.commit()

    if updated is None:
        await message.answer("Failed message task not found.")
        return

    await message.answer(f"Task #{updated} queued for retry.")


@router.message(Command("task_delete"))
async def task_delete(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /task_delete TASK_ID")
        return

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                DELETE FROM shion_tasks
                WHERE id = :task_id
                  AND status != 'running'
                RETURNING id
            """),
            {"task_id": int(parts[1])},
        )

        deleted = result.scalar_one_or_none()
        await session.commit()

    if deleted is None:
        await message.answer("Task not found or currently running.")
        return

    await message.answer(f"Task #{deleted} deleted.")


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


@router.message(Command("task_worker_status"))
async def task_worker_status(message: Message):
    if not is_admin(message):
        return

    running = (
        worker_task is not None
        and not worker_task.done()
    )

    await message.answer(
        "TASK WORKER STATUS\n\n"
        f"Worker: {'RUNNING' if running else 'STOPPED'}\n"
        f"Poll interval: {WORKER_POLL_INTERVAL}s\n"
        f"Max attempts: {MAX_ATTEMPTS}"
    )


router.startup.register(start_task_worker)
router.shutdown.register(stop_task_worker)
