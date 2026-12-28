
import asyncio
import logging
from datetime import datetime, timezone

from aiogram import Bot
from sqlalchemy import select

from database.database import SessionLocal
from database.models import Workflow

logger = logging.getLogger("SHION_CORE.scheduler")

_running = False
_task = None


async def execute_steps(bot: Bot, chat_id: int, steps: list):
    for step in steps:
        if not isinstance(step, dict):
            continue

        step_type = step.get("type")

        if step_type == "send_message":
            content = step.get("text", "")
            if content:
                await bot.send_message(chat_id, content)

        elif step_type == "delay":
            seconds = step.get("seconds", 1)
            if isinstance(seconds, (int, float)) and 0 <= seconds <= 10:
                await asyncio.sleep(seconds)


async def scheduler_loop(bot: Bot):
    global _running

    while _running:
        try:
            async with SessionLocal() as session:
                result = await session.scalars(
                    select(Workflow).where(Workflow.enabled.is_(True))
                )
                workflows = result.all()

            for workflow in workflows:
                logger.info(
                    "Enabled workflow found: id=%s name=%s",
                    workflow.id,
                    workflow.name,
                )

        except Exception:
            logger.exception("Scheduler cycle failed")

        await asyncio.sleep(30)


async def start_scheduler(bot: Bot):
    global _running, _task

    if _running:
        return

    _running = True
    _task = asyncio.create_task(scheduler_loop(bot))
    logger.info("Workflow scheduler started")


async def stop_scheduler():
    global _running, _task

    _running = False

    if _task:
        _task.cancel()

        try:
            await _task
        except asyncio.CancelledError:
            pass

        _task = None

    logger.info("Workflow scheduler stopped")
