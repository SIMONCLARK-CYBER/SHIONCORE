
import asyncio
import json
import logging
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import text

from app.config import settings
from app.bot import bot
from database.database import SessionLocal


router = Router(name="task_queue")
logger = logging.getLogger("SHION_CORE.task_queue")

WORKER_POLL_INTERVAL = 2
WORKER_RETRY_DELAY = 10
MAX_ATTEMPTS = 3

worker_task: asyncio.Task | None = None
worker_running = False


def utc_now():
    return datetime.now(timezone.utc)


def is_admin(message: Message) -> bool:
    return bool(
        message.from_user
        and message.from_user.id in settings.admins
    )


async def ensure_tables():
    async with SessionLocal() as session:
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS shion_tasks (
                id BIGSERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                status VARCHAR(30) NOT NULL DEFAULT 'pending',
                priority INTEGER NOT NULL DEFAULT 5,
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

        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS shion_task_history (
                id BIGSERIAL PRIMARY KEY,
                task_id BIGINT NOT NULL,
                event VARCHAR(60) NOT NULL,
                status VARCHAR(30),
                attempt INTEGER NOT NULL DEFAULT 0,
                details TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """))

        migrations = [
            "ALTER TABLE shion_tasks ADD COLUMN IF NOT EXISTS priority INTEGER NOT NULL DEFAULT 5",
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
            CREATE INDEX IF NOT EXISTS ix_shion_tasks_worker
            ON shion_tasks (status, available_at, priority)
        """))

        await session.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_shion_task_history_task
            ON shion_task_history (task_id, created_at DESC)
        """))

        await session.commit()


async def record_history(
    session,
    task_id: int,
    event: str,
    status: str = None,
    attempt: int = 0,
    details: str = None,
):
    await session.execute(
        text("""
            INSERT INTO shion_task_history
            (task_id, event, status, attempt, details)
            VALUES
            (:task_id, :event, :status, :attempt, :details)
        """),
        {
            "task_id": task_id,
            "event": event,
            "status": status,
            "attempt": attempt,
            "details": details,
        },
    )


async def add_task(title: str, task_type="manual", payload=None):
    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                INSERT INTO shion_tasks
                (title, task_type, payload)
                VALUES (:title, :task_type, CAST(:payload AS JSONB))
                RETURNING id
            """),
            {
                "title": title,
                "task_type": task_type,
                "payload": json.dumps(payload or {}),
            },
        )

        task_id = result.scalar_one()

        await record_history(
            session,
            task_id,
            "created",
            "pending",
            details="Task created",
        )

        await session.commit()
        return task_id


async def claim_task():
    async with SessionLocal() as session:
        result = await session.execute(text("""
            UPDATE shion_tasks
            SET status = 'running',
                attempts = attempts + 1,
                updated_at = NOW()
            WHERE id = (
                SELECT id
                FROM shion_tasks
                WHERE status = 'pending'
                  AND task_type = 'send_message'
                  AND available_at <= NOW()
                ORDER BY priority ASC, created_at ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING id, title, attempts, max_attempts, payload
        """))

        row = result.mappings().first()

        if not row:
            await session.commit()
            return None

        task = dict(row)

        await record_history(
            session,
            task["id"],
            "started",
            "running",
            task["attempts"],
            "Worker claimed task",
        )

        await session.commit()
        return task


async def complete_task(task_id: int):
    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_tasks
                SET status = 'done',
                    updated_at = NOW(),
                    completed_at = NOW(),
                    last_error = NULL
                WHERE id = :task_id
                RETURNING attempts
            """),
            {"task_id": task_id},
        )

        row = result.first()

        if row:
            await record_history(
                session,
                task_id,
                "completed",
                "done",
                row[0],
                "Task completed successfully",
            )

        await session.commit()


async def fail_task(task_id: int, error: str):
    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                SELECT attempts, max_attempts
                FROM shion_tasks
                WHERE id = :task_id
                FOR UPDATE
            """),
            {"task_id": task_id},
        )

        row = result.first()

        if not row:
            return

        attempts, max_attempts = row
        error = str(error)[:2000]

        if attempts < max_attempts:
            delay = min(300, 2 ** attempts * 5)

            await session.execute(
                text("""
                    UPDATE shion_tasks
                    SET status = 'pending',
                        available_at = NOW() + (
                            :delay * INTERVAL '1 second'
                        ),
                        updated_at = NOW(),
                        last_error = :error
                    WHERE id = :task_id
                """),
                {
                    "task_id": task_id,
                    "delay": delay,
                    "error": error,
                },
            )

            event = "retry_scheduled"
            status = "pending"

        else:
            await session.execute(
                text("""
                    UPDATE shion_tasks
                    SET status = 'failed',
                        updated_at = NOW(),
                        last_error = :error
                    WHERE id = :task_id
                """),
                {
                    "task_id": task_id,
                    "error": error,
                },
            )

            event = "failed"
            status = "failed"

        await record_history(
            session,
            task_id,
            event,
            status,
            attempts,
            error,
        )

        await session.commit()


async def recover_stale_tasks():
    async with SessionLocal() as session:
        result = await session.execute(text("""
            UPDATE shion_tasks
            SET status = 'pending',
                updated_at = NOW(),
                available_at = NOW(),
                last_error = 'Recovered after worker interruption'
            WHERE status = 'running'
              AND updated_at < NOW() - INTERVAL '5 minutes'
            RETURNING id, attempts
        """))

        rows = result.fetchall()

        for task_id, attempts in rows:
            await record_history(
                session,
                task_id,
                "recovered",
                "pending",
                attempts,
                "Recovered stale running task",
            )

        await session.commit()


async def execute_task(task):
    payload = task.get("payload") or {}

    chat_id = payload.get("chat_id")
    message_text = payload.get("message")

    if not chat_id or not message_text:
        raise ValueError(
            "Task payload requires chat_id and message"
        )

    await bot.send_message(
        chat_id=int(chat_id),
        text=str(message_text),
    )


async def worker_loop():
    global worker_running

    initialized = False

    try:
        while True:
            try:
                if not initialized:
                    await ensure_tables()
                    await recover_stale_tasks()
                    initialized = True
                    worker_running = True
                    logger.info("Task worker initialized")

                task = await claim_task()

                if not task:
                    await asyncio.sleep(WORKER_POLL_INTERVAL)
                    continue

                try:
                    await execute_task(task)
                    await complete_task(task["id"])

                except asyncio.CancelledError:
                    raise

                except Exception as exc:
                    logger.exception(
                        "Task %s execution failed",
                        task["id"],
                    )
                    await fail_task(task["id"], str(exc))

            except asyncio.CancelledError:
                raise

            except Exception:
                logger.exception("Task worker loop error")

                if not initialized:
                    worker_running = False

                await asyncio.sleep(WORKER_RETRY_DELAY)

    finally:
        worker_running = False
        logger.info("Task worker stopped")


async def start_task_worker():
    global worker_task

    if worker_task and not worker_task.done():
        return

    worker_task = asyncio.create_task(worker_loop())


async def stop_task_worker():
    global worker_task

    if worker_task and not worker_task.done():
        worker_task.cancel()

        try:
            await worker_task
        except asyncio.CancelledError:
            pass

    worker_task = None


@router.message(Command("task_add"))
async def task_add_handler(message: Message):
    if not is_admin(message):
        return

    title = message.text.partition(" ")[2].strip()

    if not title:
        await message.answer("Usage: /task_add Task title")
        return

    task_id = await add_task(title)

    await message.answer(
        f"Task #{task_id} created successfully."
    )


@router.message(Command("task_add_message"))
async def task_add_message_handler(message: Message):
    if not is_admin(message):
        return

    content = message.text.partition(" ")[2].strip()

    if not content:
        await message.answer(
            "Usage: /task_add_message Your message"
        )
        return

    task_id = await add_task(
        title="Send Telegram message",
        task_type="send_message",
        payload={
            "chat_id": message.chat.id,
            "message": content,
        },
    )

    await message.answer(
        f"Message task #{task_id} added to queue."
    )


@router.message(Command("task_list"))
async def task_list_handler(message: Message):
    if not is_admin(message):
        return

    async with SessionLocal() as session:
        result = await session.execute(text("""
            SELECT id, title, status, priority, attempts
            FROM shion_tasks
            ORDER BY id DESC
            LIMIT 20
        """))

        rows = result.fetchall()

    if not rows:
        await message.answer("No tasks found.")
        return

    lines = ["TASK QUEUE"]

    for row in rows:
        lines.append(
            f"#{row.id} | {row.title[:50]}\n"
            f"Status: {row.status} | Priority: {row.priority} "
            f"| Attempts: {row.attempts}"
        )

    await message.answer("\n\n".join(lines))


@router.message(Command("task_priority"))
async def task_priority_handler(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split()

    if len(parts) != 3:
        await message.answer(
            "Usage: /task_priority TASK_ID PRIORITY"
        )
        return

    try:
        task_id = int(parts[1])
        priority = int(parts[2])

        if not 1 <= priority <= 10:
            raise ValueError

    except ValueError:
        await message.answer("Invalid task ID or priority (1-10).")
        return

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_tasks
                SET priority = :priority,
                    updated_at = NOW()
                WHERE id = :task_id
                RETURNING attempts, status
            """),
            {"task_id": task_id, "priority": priority},
        )

        row = result.first()

        if row:
            await record_history(
                session,
                task_id,
                "priority_changed",
                row.status,
                row.attempts,
                f"Priority changed to {priority}",
            )

        await session.commit()

    await message.answer(
        f"Task #{task_id} priority updated."
        if row else "Task not found."
    )


@router.message(Command("task_done"))
async def task_done_handler(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split()

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /task_done TASK_ID")
        return

    task_id = int(parts[1])

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_tasks
                SET status = 'done',
                    updated_at = NOW(),
                    completed_at = NOW()
                WHERE id = :task_id
                RETURNING attempts
            """),
            {"task_id": task_id},
        )

        row = result.first()

        if row:
            await record_history(
                session,
                task_id,
                "manually_completed",
                "done",
                row.attempts,
                "Marked done manually",
            )

        await session.commit()

    await message.answer(
        f"Task #{task_id} marked as done."
        if row else "Task not found."
    )


@router.message(Command("task_retry"))
async def task_retry_handler(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split()

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /task_retry TASK_ID")
        return

    task_id = int(parts[1])

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_tasks
                SET status = 'pending',
                    attempts = 0,
                    available_at = NOW(),
                    updated_at = NOW(),
                    last_error = NULL,
                    completed_at = NULL
                WHERE id = :task_id
                RETURNING attempts
            """),
            {"task_id": task_id},
        )

        row = result.first()

        if row:
            await record_history(
                session,
                task_id,
                "manual_retry",
                "pending",
                0,
                "Task manually queued for retry",
            )

        await session.commit()

    await message.answer(
        f"Task #{task_id} queued for retry."
        if row else "Task not found."
    )


@router.message(Command("task_delete"))
async def task_delete_handler(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split()

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /task_delete TASK_ID")
        return

    task_id = int(parts[1])

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                SELECT status, attempts
                FROM shion_tasks
                WHERE id = :task_id
                FOR UPDATE
            """),
            {"task_id": task_id},
        )

        row = result.first()

        if row:
            await record_history(
                session,
                task_id,
                "deleted",
                row.status,
                row.attempts,
                "Task deleted",
            )

            await session.execute(
                text("""
                    DELETE FROM shion_tasks
                    WHERE id = :task_id
                """),
                {"task_id": task_id},
            )

        await session.commit()

    await message.answer(
        f"Task #{task_id} deleted."
        if row else "Task not found."
    )


@router.message(Command("task_stats"))
async def task_stats_handler(message: Message):
    if not is_admin(message):
        return

    async with SessionLocal() as session:
        result = await session.execute(text("""
            SELECT
                COUNT(*),
                COUNT(*) FILTER (WHERE status = 'pending'),
                COUNT(*) FILTER (WHERE status = 'running'),
                COUNT(*) FILTER (WHERE status = 'done'),
                COUNT(*) FILTER (WHERE status = 'failed')
            FROM shion_tasks
        """))

        total, pending, running, done, failed = result.one()

    await message.answer(
        "TASK QUEUE STATS\n\n"
        f"Total: {total}\n"
        f"Pending: {pending}\n"
        f"Running: {running}\n"
        f"Done: {done}\n"
        f"Failed: {failed}"
    )


@router.message(Command("task_worker_status"))
async def task_worker_status_handler(message: Message):
    if not is_admin(message):
        return

    status = "RUNNING" if worker_running else "STOPPED"
    await message.answer(f"Task Worker: {status}")


@router.message(Command("task_history"))
async def task_history_handler(message: Message):
    if not is_admin(message):
        return

    parts = message.text.split()

    if len(parts) > 2:
        await message.answer(
            "Usage: /task_history or /task_history TASK_ID"
        )
        return

    task_id = None

    if len(parts) == 2:
        if not parts[1].isdigit():
            await message.answer("Invalid task ID.")
            return

        task_id = int(parts[1])

    async with SessionLocal() as session:
        if task_id is None:
            result = await session.execute(text("""
                SELECT task_id, event, status, attempt, details, created_at
                FROM shion_task_history
                ORDER BY created_at DESC
                LIMIT 20
            """))
        else:
            result = await session.execute(
                text("""
                    SELECT task_id, event, status, attempt, details, created_at
                    FROM shion_task_history
                    WHERE task_id = :task_id
                    ORDER BY created_at DESC
                    LIMIT 30
                """),
                {"task_id": task_id},
            )

        rows = result.fetchall()

    if not rows:
        await message.answer("No task history found.")
        return

    lines = ["TASK HISTORY"]

    for row in rows:
        created = row.created_at.strftime("%Y-%m-%d %H:%M:%S")

        lines.append(
            f"Task #{row.task_id}\n"
            f"Event: {row.event}\n"
            f"Status: {row.status or '-'}\n"
            f"Attempt: {row.attempt}\n"
            f"Details: {(row.details or '-')[:160]}\n"
            f"Time: {created} UTC"
        )

    await message.answer("\n\n".join(lines))


router.startup.register(start_task_worker)
router.shutdown.register(stop_task_worker)
