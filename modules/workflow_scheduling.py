from datetime import datetime, timedelta, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from database.database import SessionLocal
from database.models import User, Workflow
from core.workflow_engine import validate_workflow, WorkflowExecutionError


router = Router(name="workflow_scheduling")


def utc_now():
    return datetime.now(timezone.utc)


@router.message(Command("workflow_schedule"))
async def schedule_workflow(message: Message):
    parts = (message.text or "").split()

    if len(parts) != 3:
        await message.answer(
            "Usage:\n/workflow_schedule WORKFLOW_ID MINUTES\n\n"
            "Example:\n/workflow_schedule 3 15"
        )
        return

    try:
        workflow_id = int(parts[1])
        minutes = int(parts[2])
    except ValueError:
        await message.answer("Workflow ID and minutes must be numbers.")
        return

    if workflow_id < 1 or not 1 <= minutes <= 525600:
        await message.answer("Invalid workflow ID or time. Maximum: 365 days.")
        return

    async with SessionLocal() as session:
        result = await session.execute(
            select(Workflow)
            .join(User, Workflow.user_id == User.id)
            .where(
                Workflow.id == workflow_id,
                User.telegram_id == message.from_user.id,
            )
        )
        workflow = result.scalar_one_or_none()

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        # Workflow خالی یا خراب نباید زمان‌بندی شود
        try:
            validate_workflow(workflow.definition)
        except WorkflowExecutionError as error:
            await message.answer(f"Cannot schedule: {error}")
            return

        if not workflow.definition["steps"]:
            await message.answer(
                "This workflow has no steps.\n"
                "Add one first with /workflow_add_message"
            )
            return

        scheduled_at = utc_now() + timedelta(minutes=minutes)

        workflow.enabled = True
        workflow.chat_id = message.chat.id
        workflow.scheduled_at = scheduled_at

        await session.commit()

    await message.answer(
        f"Workflow #{workflow_id} scheduled successfully.\n"
        f"Execution in {minutes} minute(s).\n"
        f"Time: {scheduled_at.strftime('%Y-%m-%d %H:%M UTC')}"
    )


@router.message(Command("workflow_unschedule"))
async def unschedule_workflow(message: Message):
    parts = (message.text or "").split()

    if len(parts) != 2:
        await message.answer(
            "Usage:\n/workflow_unschedule WORKFLOW_ID\n\n"
            "Example:\n/workflow_unschedule 3"
        )
        return

    try:
        workflow_id = int(parts[1])
    except ValueError:
        await message.answer("Workflow ID must be a number.")
        return

    async with SessionLocal() as session:
        result = await session.execute(
            select(Workflow)
            .join(User, Workflow.user_id == User.id)
            .where(
                Workflow.id == workflow_id,
                User.telegram_id == message.from_user.id,
            )
        )
        workflow = result.scalar_one_or_none()

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        if workflow.scheduled_at is None:
            await message.answer("This workflow is not scheduled.")
            return

        workflow.scheduled_at = None
        await session.commit()

    await message.answer(
        f"Schedule for workflow #{workflow_id} cancelled."
    )
