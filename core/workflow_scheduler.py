
import asyncio
import logging

from aiogram import Bot

from core.workflow_engine import (
    execute_workflow,
    WorkflowExecutionError,
)

logger = logging.getLogger("SHION_CORE.scheduler")

_running = False
_task = None
_scheduler_lock = asyncio.Lock()

POLL_INTERVAL = 30


async def execute_steps(
    bot: Bot,
    chat_id: int,
    steps: list,
) -> int:
    """
    Execute a list of workflow steps through the central engine.
    """
    return await execute_workflow(
        bot=bot,
        chat_id=chat_id,
        definition={"steps": steps},
    )


async def scheduler_loop(bot: Bot):
    global _running

    logger.info("Workflow scheduler loop started.")

    while _running:
        try:
            # Scheduled execution is not available yet.
            # The current Workflow model has no schedule or target chat fields.
            logger.debug(
                "Scheduler heartbeat. Automatic execution is not configured."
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
            logger.warning("Workflow scheduler is already running.")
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

        if task is None:
            return

        if not task.done():
            task.cancel()

        try:
            await task
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.exception("Workflow scheduler shutdown failed.")

        logger.info("Workflow scheduler stopped.")


def scheduler_status() -> dict:
    active = _task is not None and not _task.done()

    return {
        "running": active,
        "automatic_execution": False,
        "poll_interval": POLL_INTERVAL,
    }
