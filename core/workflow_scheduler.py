
import asyncio
import logging
from datetime import datetime, timezone

from aiogram import Bot
from sqlalchemy import select

from database.database import SessionLocal
from database.models import Workflow
from core.workflow_engine import (
    execute_workflow,
    WorkflowExecutionError,
)

logger = logging.getLogger("SHION_CORE.scheduler")

POLL_INTERVAL = 15

_running = False
_task = None
_scheduler_lock = asyncio.Lock()


async def claim_due_workflows():
    now = datetime.now(timezone.utc)
    claimed = []

    async with SessionLocal() as session:
        async with session.begin():
            result = await session.scalars(
                select(Workflow)
                .where(
                    Workflow.enabled.is_(True),
                    Workflow.scheduled_at.is_not(None),
                    Workflow.scheduled_at <= now,
                    Workflow.chat_id.is_not(None),
                )
                .with_for_update(skip_locked=True)
            )

            for workflow in result.all():
                claimed.append({
                    "id": workflow.id,
                    "chat_id": workflow.chat_id,
                    "definition": workflow.definition,
                })

                # One-time execution
                workflow.enabled = False

    return claimed


async def mark_workflow_completed(workflow_id: int):
    async with SessionLocal() as session:
        workflow = await session.get(
            Workflow,
            workflow_id,
        )

        if workflow is not None:
            workflow.last_run_at = datetime.now(timezone.utc)
            await session.commit()


async def run_scheduled_workflow(bot: Bot, item: dict):
    workflow_id = item["id"]

    try:
        completed = await execute_workflow(
            bot=bot,
            chat_id=item["chat_id"],
            definition=item["definition"],
        )

        await mark_workflow_completed(workflow_id)

        logger.info(
            "Scheduled workflow completed: id=%s steps=%s",
            workflow_id,
            completed,
        )

    except WorkflowExecutionError:
        logger.exception(
            "Scheduled workflow failed: id=%s",
            workflow_id,
        )

    except asyncio.CancelledError:
        logger.warning(
            "Scheduled workflow cancelled: id=%s",
            workflow_id,
        )
        raise

    except Exception:
        logger.exception(
            "Unexpected scheduler error: id=%s",
            workflow_id,
        )


async def scheduler_loop(bot: Bot):
    global _running

    logger.info("Workflow scheduler loop started.")

    while _running:
        try:
            workflows = await claim_due_workflows()

            for item in workflows:
                if not _running:
                    break

                await run_scheduled_workflow(
                    bot=bot,
                    item=item,
                )

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception("Scheduler cycle failed.")

        try:
            await asyncio.sleep(POLL_INTERVAL)
        except asyncio.CancelledError:
            raise

    logger.info("Workflow scheduler loop stopped.")


async def start_scheduler(bot: Bot):
    global _running, _task

    async with _scheduler_lock:
        if _task is not None and not _task.done():
            logger.warning(
                "Workflow scheduler is already running."
            )
            return

        _running = True

        _task = asyncio.create_task(
            scheduler_loop(bot),
            name="shion-workflow-scheduler",
        )

    logger.info("Workflow scheduler started.")


async def stop_scheduler():
    global _running, _task

    async with _scheduler_lock:
        _running = False
        task = _task
        _task = None

    if task is not None:
        if not task.done():
            task.cancel()

        try:
            await task
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.exception(
                "Scheduler shutdown failed."
            )

    logger.info("Workflow scheduler stopped.")


def scheduler_status() -> dict:
    active = _task is not None and not _task.done()

    return {
        "running": active,
        "poll_interval": POLL_INTERVAL,
        "mode": "one_time_scheduled_execution",
    }
