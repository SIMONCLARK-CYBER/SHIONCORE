
import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, func

from database.database import SessionLocal
from database.models import Workflow
from core.users import get_internal_user_id
from core.workflow_scheduler import scheduler_status

router = Router(name="workflow_status")
logger = logging.getLogger("SHION_CORE.workflow_status")


@router.message(Command("workflow_status"))
async def workflow_status(message: Message):
    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        total = await session.scalar(
            select(func.count())
            .select_from(Workflow)
            .where(Workflow.user_id == user_id)
        )

        enabled = await session.scalar(
            select(func.count())
            .select_from(Workflow)
            .where(
                Workflow.user_id == user_id,
                Workflow.enabled.is_(True),
            )
        )

        scheduled = await session.scalar(
            select(func.count())
            .select_from(Workflow)
            .where(
                Workflow.user_id == user_id,
                Workflow.enabled.is_(True),
                Workflow.scheduled_at.is_not(None),
            )
        )

    scheduler = scheduler_status()

    await message.answer(
        "<b>SHION WORKFLOW STATUS</b>\n\n"
        f"Total workflows: {total or 0}\n"
        f"Enabled workflows: {enabled or 0}\n"
        f"Scheduled workflows: {scheduled or 0}\n\n"
        f"Scheduler running: {'Yes' if scheduler['running'] else 'No'}\n"
        f"Polling interval: {scheduler['poll_interval']} seconds\n"
        f"Mode: {scheduler['mode']}",
        parse_mode="HTML",
    )
