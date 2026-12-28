
import html
import logging
import math
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, delete

from database.database import SessionLocal
from database.models import Workflow
from core.users import get_internal_user_id
from core.workflow_engine import (
    execute_workflow,
    WorkflowExecutionError,
)

router = Router(name="flow")
logger = logging.getLogger("SHION_CORE.flow")

MAX_STEPS = 20
MAX_MESSAGE_LENGTH = 4000
MAX_DELAY = 10


def parse_workflow_id(text: str):
    parts = text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].strip().isdigit():
        return None

    return int(parts[1].strip())


def get_steps(definition):
    if not isinstance(definition, dict):
        return []

    steps = definition.get("steps", [])
    return steps if isinstance(steps, list) else []


def validate_steps(steps):
    if not isinstance(steps, list):
        return False

    if not steps or len(steps) > MAX_STEPS:
        return False

    for step in steps:
        if not isinstance(step, dict):
            return False

        step_type = step.get("type")

        if step_type == "send_message":
            content = step.get("text")

            if not isinstance(content, str) or not content.strip():
                return False

            if len(content) > MAX_MESSAGE_LENGTH:
                return False

        elif step_type == "delay":
            seconds = step.get("seconds")

            if (
                not isinstance(seconds, (int, float))
                or isinstance(seconds, bool)
                or not math.isfinite(seconds)
                or not 0 <= seconds <= MAX_DELAY
            ):
                return False

        else:
            return False

    return True


@router.message(Command("workflow_create"))
async def create_workflow(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].strip():
        await message.answer("Usage: /workflow_create Workflow Name")
        return

    name = parts[1].strip()

    if len(name) > 150:
        await message.answer("Workflow name is too long.")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = Workflow(
            user_id=user_id,
            name=name,
            definition={"steps": []},
            enabled=False,
        )

        session.add(workflow)
        await session.commit()
        await session.refresh(workflow)
        workflow_id = workflow.id

    await message.answer(
        "Workflow created successfully.\n"
        f"ID: {workflow_id}\n"
        f"Name: {html.escape(name)}\n\n"
        f"Add a message with:\n"
        f"/workflow_add_message {workflow_id} Your message"
    )


@router.message(Command("workflows"))
async def show_workflows(message: Message):
    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.scalars(
            select(Workflow)
            .where(Workflow.user_id == user_id)
            .order_by(Workflow.id.desc())
            .limit(50)
        )
        workflows = result.all()

    if not workflows:
        await message.answer("No workflows found.")
        return

    lines = ["<b>YOUR WORKFLOWS</b>"]

    for item in workflows:
        status = "Enabled" if item.enabled else "Disabled"

        scheduled = (
            item.scheduled_at.isoformat()
            if item.scheduled_at
            else "Not scheduled"
        )

        lines.append(
            f"\n<b>ID:</b> {item.id}\n"
            f"<b>Name:</b> {html.escape(item.name)}\n"
            f"<b>Status:</b> {status}\n"
            f"<b>Steps:</b> {len(get_steps(item.definition))}\n"
            f"<b>Schedule:</b> {html.escape(scheduled)}"
        )

    await message.answer("\n".join(lines))


@router.message(Command("workflow_add_message"))
async def add_message(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) != 3 or not parts[1].isdigit():
        await message.answer(
            "Usage: /workflow_add_message ID Your message"
        )
        return

    workflow_id = int(parts[1])
    content = parts[2].strip()

    if not content or len(content) > MAX_MESSAGE_LENGTH:
        await message.answer(
            "Message must contain 1 to 4000 characters."
        )
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        definition = (
            workflow.definition
            if isinstance(workflow.definition, dict)
            else {}
        )
        steps = get_steps(definition)

        if len(steps) >= MAX_STEPS:
            await message.answer(
                f"Maximum {MAX_STEPS} steps allowed."
            )
            return

        steps.append({
            "type": "send_message",
            "text": content,
        })

        workflow.definition = {
            **definition,
            "steps": steps,
        }

        await session.commit()

    await message.answer(
        "Message step added.\n"
        f"Workflow: {workflow_id}\n"
        f"Steps: {len(steps)}"
    )


@router.message(Command("workflow_add_delay"))
async def add_delay(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) != 3 or not parts[1].isdigit():
        await message.answer(
            "Usage: /workflow_add_delay ID SECONDS"
        )
        return

    workflow_id = int(parts[1])

    try:
        seconds = float(parts[2])
    except ValueError:
        await message.answer("Seconds must be a number.")
        return

    if not math.isfinite(seconds) or not 0 <= seconds <= MAX_DELAY:
        await message.answer(
            f"Delay must be between 0 and {MAX_DELAY} seconds."
        )
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        definition = (
            workflow.definition
            if isinstance(workflow.definition, dict)
            else {}
        )
        steps = get_steps(definition)

        if len(steps) >= MAX_STEPS:
            await message.answer(
                f"Maximum {MAX_STEPS} steps allowed."
            )
            return

        steps.append({
            "type": "delay",
            "seconds": seconds,
        })

        workflow.definition = {
            **definition,
            "steps": steps,
        }

        await session.commit()

    await message.answer(
        "Delay step added.\n"
        f"Workflow: {workflow_id}\n"
        f"Steps: {len(steps)}"
    )


@router.message(Command("workflow_steps"))
async def show_steps(message: Message):
    workflow_id = parse_workflow_id(message.text)

    if workflow_id is None:
        await message.answer("Usage: /workflow_steps ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        steps = get_steps(workflow.definition)

        if not steps:
            await message.answer("This workflow has no steps.")
            return

        lines = [f"<b>WORKFLOW #{workflow_id}</b>"]

        for index, step in enumerate(steps, 1):
            if not isinstance(step, dict):
                lines.append(f"{index}. Invalid step")
                continue

            if step.get("type") == "send_message":
                content = html.escape(
                    str(step.get("text", ""))
                )
                lines.append(f"{index}. MESSAGE: {content}")

            elif step.get("type") == "delay":
                lines.append(
                    f"{index}. DELAY: "
                    f"{step.get('seconds')} seconds"
                )

            else:
                lines.append(f"{index}. Invalid step")

    await message.answer("\n".join(lines))


@router.message(Command("workflow_clear_steps"))
async def clear_steps(message: Message):
    workflow_id = parse_workflow_id(message.text)

    if workflow_id is None:
        await message.answer(
            "Usage: /workflow_clear_steps ID"
        )
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        workflow.definition = {"steps": []}
        workflow.enabled = False
        workflow.scheduled_at = None
        workflow.chat_id = None

        await session.commit()

    await message.answer(
        "Workflow steps cleared.\n"
        "Workflow disabled and schedule cancelled."
    )


@router.message(Command("workflow_enable"))
async def enable_workflow(message: Message):
    workflow_id = parse_workflow_id(message.text)

    if workflow_id is None:
        await message.answer("Usage: /workflow_enable ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        if not validate_steps(get_steps(workflow.definition)):
            await message.answer(
                "Cannot enable this workflow.\n"
                "Add valid steps first."
            )
            return

        workflow.enabled = True
        await session.commit()

    await message.answer("Workflow enabled.")


@router.message(Command("workflow_disable"))
async def disable_workflow(message: Message):
    workflow_id = parse_workflow_id(message.text)

    if workflow_id is None:
        await message.answer("Usage: /workflow_disable ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        workflow.enabled = False
        await session.commit()

    await message.answer("Workflow disabled.")


@router.message(Command("workflow_schedule"))
async def schedule_workflow(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) != 3 or not parts[1].isdigit():
        await message.answer(
            "Usage:\n"
            "/workflow_schedule ID YYYY-MM-DDTHH:MM:SS+01:00\n\n"
            "Example:\n"
            "/workflow_schedule 1 2026-12-29T18:00:00+01:00"
        )
        return

    workflow_id = int(parts[1])

    try:
        scheduled_at = datetime.fromisoformat(parts[2])
    except ValueError:
        await message.answer(
            "Invalid date format. Use ISO 8601 with timezone."
        )
        return

    if scheduled_at.tzinfo is None or scheduled_at.utcoffset() is None:
        await message.answer(
            "Timezone is required.\n"
            "Example: 2026-12-29T18:00:00+01:00"
        )
        return

    scheduled_at = scheduled_at.astimezone(timezone.utc)

    if scheduled_at <= datetime.now(timezone.utc):
        await message.answer(
            "Scheduled time must be in the future."
        )
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        if not validate_steps(get_steps(workflow.definition)):
            await message.answer(
                "This workflow has no valid steps.\n"
                "Add steps before scheduling it."
            )
            return

        workflow.chat_id = message.chat.id
        workflow.scheduled_at = scheduled_at
        workflow.enabled = True

        await session.commit()

    await message.answer(
        "Workflow scheduled successfully.\n"
        f"ID: {workflow_id}\n"
        f"Execution time (UTC): "
        f"{scheduled_at.strftime('%Y-%m-%d %H:%M:%S')}"
    )


@router.message(Command("workflow_unschedule"))
async def unschedule_workflow(message: Message):
    workflow_id = parse_workflow_id(message.text)

    if workflow_id is None:
        await message.answer(
            "Usage: /workflow_unschedule ID"
        )
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        workflow.enabled = False
        workflow.scheduled_at = None
        workflow.chat_id = None

        await session.commit()

    await message.answer(
        "Workflow schedule cancelled.\n"
        "Workflow disabled."
    )


@router.message(Command("workflow_delete"))
async def delete_workflow(message: Message):
    workflow_id = parse_workflow_id(message.text)

    if workflow_id is None:
        await message.answer("Usage: /workflow_delete ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.execute(
            delete(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )
        await session.commit()
        deleted = result.rowcount

    if deleted:
        await message.answer("Workflow deleted.")
    else:
        await message.answer("Workflow not found.")


@router.message(Command("workflow_run"))
async def run_workflow(message: Message):
    workflow_id = parse_workflow_id(message.text)

    if workflow_id is None:
        await message.answer("Usage: /workflow_run ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        definition = workflow.definition
        enabled = workflow.enabled

    if not enabled:
        await message.answer(
            "Workflow is disabled.\n"
            "Enable it first with /workflow_enable ID"
        )
        return

    if not validate_steps(get_steps(definition)):
        await message.answer("Workflow has no valid steps.")
        return

    await message.answer("Workflow execution started.")

    try:
        completed = await execute_workflow(
            bot=message.bot,
            chat_id=message.chat.id,
            definition=definition,
        )

    except WorkflowExecutionError as error:
        await message.answer(
            f"Workflow error: {html.escape(str(error))}"
        )
        return

    except Exception:
        logger.exception(
            "Workflow execution failed: id=%s",
            workflow_id,
        )
        await message.answer(
            "Workflow execution failed. Check Railway logs."
        )
        return

    await message.answer(
        "Workflow completed successfully.\n"
        f"Steps executed: {completed}"
    )
