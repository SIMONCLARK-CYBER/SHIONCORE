import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from database.database import SessionLocal
from database.models import Workflow
from core.workflow_engine import execute_workflow


logger = logging.getLogger("SHION_CORE.workflow_scheduler")

POLL_INTERVAL = 15
RETRY_DELAY = 60
CLAIM_TIMEOUT = 300

_scheduler_task = None
_scheduler_lock = asyncio.Lock()
_running = False


def utc_now():
    return datetime.now(timezone.utc)


async def claim_due_workflow():
    """
    Atomically claim one due workflow.
    The database transaction ends before Telegram execution.
    """

    now = utc_now()
    lease_until = now + timedelta(seconds=CLAIM_TIMEOUT)

    async with SessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(Workflow)
                .where(
                    Workflow.enabled.is_(True),
                    Workflow.scheduled_at.is_not(None),
                    Workflow.scheduled_at <= now,
                    Workflow.chat_id.is_not(None),
                )
                .order_by(Workflow.scheduled_at.asc())
                .limit(1)
                .with_for_update(skip_locked=True)
            )

            workflow = result.scalar_one_or_none()

            if workflow is None:
                return None

            workflow_id = workflow.id
            chat_id = workflow.chat_id
            definition = workflow.definition

            # Temporary lease prevents another worker from claiming it.
            workflow.scheduled_at = lease_until

    return {
        "id": workflow_id,
        "chat_id": chat_id,
        "definition": definition,
        "lease_until": lease_until,
    }


async def finalize_workflow(workflow_id, lease_until):
    now = utc_now()

    async with SessionLocal() as session:
        async with session.begin():
            await session.execute(
                update(Workflow)
                .where(
                    Workflow.id == workflow_id,
                    Workflow.enabled.is_(True),
                    Workflow.scheduled_at == lease_until,
                )
                .values(
                    enabled=False,
                    scheduled_at=None,
                    last_run_at=now,
                )
            )


async def retry_workflow(workflow_id, lease_until):
    retry_at = utc_now() + timedelta(seconds=RETRY_DELAY)

    async with SessionLocal() as session:
        async with session.begin():
            await session.execute(
                update(Workflow)
                .where(
                    Workflow.id == workflow_id,
                    Workflow.enabled.is_(True),
                    Workflow.scheduled_at == lease_until,
                )
                .values(scheduled_at=retry_at)
            )


async def process_due_workflow(bot):
    job = await claim_due_workflow()

    if job is None:
        return False

    workflow_id = job["id"]

    try:
        await execute_workflow(
            bot,
            job["chat_id"],
            job["definition"],
        )

        await finalize_workflow(
            workflow_id,
            job["lease_until"],
        )

        logger.info(
            "Workflow %s completed successfully",
            workflow_id,
        )

    except asyncio.CancelledError:
        # Keep the lease. Another scheduler can retry after it expires.
        raise

    except Exception:
        logger.exception(
            "Workflow %s execution failed",
            workflow_id,
        )

        try:
            await retry_workflow(
                workflow_id,
                job["lease_until"],
            )
        except Exception:
            logger.exception(
                "Could not schedule retry for workflow %s",
                workflow_id,
            )

    return True


async def scheduler_loop(bot):
    global _running

    _running = True
    logger.info("Workflow scheduler started")

    try:
        while _running:
            try:
                processed = await process_due_workflow(bot)

                if not processed:
                    await asyncio.sleep(POLL_INTERVAL)

            except asyncio.CancelledError:
                raise

            except Exception:
                logger.exception("Scheduler iteration failed")
                await asyncio.sleep(RETRY_DELAY)

    finally:
        _running = False
        logger.info("Workflow scheduler stopped")


async def start_scheduler(bot):
    global _scheduler_task

    async with _scheduler_lock:
        if _scheduler_task and not _scheduler_task.done():
            logger.warning("Scheduler is already running")
            return

        _scheduler_task = asyncio.create_task(
            scheduler_loop(bot),
            name="shion-workflow-scheduler",
        )


async def stop_scheduler():
    global _scheduler_task, _running

    async with _scheduler_lock:
        if _scheduler_task is None:
            return

        _running = False
        _scheduler_task.cancel()

        try:
            await _scheduler_task
        except asyncio.CancelledError:
            pass

        _scheduler_task = None


def scheduler_status():
    return {
        "running": bool(
            _scheduler_task
            and not _scheduler_task.done()
        ),
        "poll_interval": POLL_INTERVAL,
        "mode": "polling",
    }
