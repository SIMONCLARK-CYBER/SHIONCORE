
import asyncio
import logging
import time

from datetime import datetime, timezone

from sqlalchemy import select

from database.database import SessionLocal
from database.models import Workflow
from core.workflow_engine import execute_workflow


logger = logging.getLogger("SHION_CORE.workflow_scheduler")

POLL_INTERVAL = 15
RETRY_DELAY = 60

_scheduler_task = None
_scheduler_lock = asyncio.Lock()
_running = False


async def process_due_workflow(bot):
    now = datetime.now(timezone.utc)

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
                return False

            workflow_id = workflow.id
            chat_id = workflow.chat_id
            definition = workflow.definition

            try:
                await execute_workflow(
                    bot,
                    chat_id,
                    definition,
                )

                workflow.enabled = False
                workflow.last_run_at = datetime.now(timezone.utc)

                logger.info(
                    "Scheduled workflow %s completed successfully",
                    workflow_id,
                )

            except asyncio.CancelledError:
                raise

            except Exception:
                logger.exception(
                    "Scheduled workflow %s failed",
                    workflow_id,
                )
                raise

    return True


async def scheduler_loop(bot):
    global _running

    _running = True

    logger.info("SHION workflow scheduler started")

    while _running:
        try:
            processed = await process_due_workflow(bot)

            if not processed:
                await asyncio.sleep(POLL_INTERVAL)

        except asyncio.CancelledError:
            logger.info("Workflow scheduler cancellation requested")
            break

        except Exception:
            logger.exception("Workflow scheduler iteration failed")
            await asyncio.sleep(RETRY_DELAY)

    _running = False
    logger.info("SHION workflow scheduler stopped")


async def start_scheduler(bot):
    global _scheduler_task

    async with _scheduler_lock:
        if _scheduler_task and not _scheduler_task.done():
            logger.warning("Workflow scheduler is already running")
            return

        _scheduler_task = asyncio.create_task(
            scheduler_loop(bot),
            name="shion-workflow-scheduler",
        )

        logger.info("Workflow scheduler task created")


async def stop_scheduler():
    global _scheduler_task, _running

    async with _scheduler_lock:
        if not _scheduler_task:
            return

        _running = False
        _scheduler_task.cancel()

        try:
            await _scheduler_task
        except asyncio.CancelledError:
            pass

        _scheduler_task = None

        logger.info("Workflow scheduler shutdown completed")


def scheduler_status():
    return {
        "running": bool(
            _scheduler_task
            and not _scheduler_task.done()
        ),
        "task_name": (
            _scheduler_task.get_name()
            if _scheduler_task
            else None
        ),
    }
