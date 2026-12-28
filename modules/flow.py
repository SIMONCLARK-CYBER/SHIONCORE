
import html

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from database.database import SessionLocal
from database.models import Workflow
from core.users import get_internal_user_id

router = Router(name="flow")


async def get_owned_workflow(workflow_id: int, user_id: int):
    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )
        return workflow


@router.message(Command("workflow_add_message"))
async def add_message(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) < 3 or not parts[1].isdigit():
        await message.answer(
            "Usage:\n/workflow_add_message ID Your message"
        )
        return

    workflow_id = int(parts[1])
    message_text = parts[2].strip()

    if not message_text:
        await message.answer("Message cannot be empty.")
        return

    if len(message_text) > 4000:
        await message.answer("Message is too long. Maximum: 4000 characters.")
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

        definition = workflow.definition or {}
        steps = definition.get("steps", [])

        if not isinstance(steps, list):
            steps = []

        if len(steps) >= 20:
            await message.answer("Maximum 20 steps allowed.")
            return

        steps.append({
            "type": "send_message",
            "text": message_text,
        })

        workflow.definition = {
            **definition,
            "steps": steps,
        }

        await session.commit()

    await message.answer(
        f"Message step added successfully.\n"
        f"Workflow ID: {workflow_id}\n"
        f"Total steps: {len(steps)}"
    )


@router.message(Command("workflow_add_delay"))
async def add_delay(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) != 3 or not parts[1].isdigit():
        await message.answer(
            "Usage:\n/workflow_add_delay ID SECONDS"
        )
        return

    workflow_id = int(parts[1])

    try:
        seconds = float(parts[2])
    except ValueError:
        await message.answer("Seconds must be a number.")
        return

    if not 0 <= seconds <= 10:
        await message.answer("Delay must be between 0 and 10 seconds.")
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

        definition = workflow.definition or {}
        steps = definition.get("steps", [])

        if not isinstance(steps, list):
            steps = []

        if len(steps) >= 20:
            await message.answer("Maximum 20 steps allowed.")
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
        f"Delay step added successfully.\n"
        f"Workflow ID: {workflow_id}\n"
        f"Delay: {seconds} seconds\n"
        f"Total steps: {len(steps)}"
    )


@router.message(Command("workflow_steps"))
async def show_steps(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage:\n/workflow_steps ID")
        return

    workflow_id = int(parts[1])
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

        definition = workflow.definition or {}
        steps = definition.get("steps", [])

    if not steps:
        await message.answer("This workflow has no steps.")
        return

    lines = [f"WORKFLOW #{workflow_id}"]

    for index, step in enumerate(steps, start=1):
        if step.get("type") == "send_message":
            content = html.escape(step.get("text", ""))
            lines.append(f"\n{index}. MESSAGE\n{content}")

        elif step.get("type") == "delay":
            lines.append(
                f"\n{index}. DELAY\n{step.get('seconds')} seconds"
            )

        else:
            lines.append(f"\n{index}. UNKNOWN STEP")

    await message.answer("\n".join(lines))


@router.message(Command("workflow_clear_steps"))
async def clear_steps(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage:\n/workflow_clear_steps ID")
        return

    workflow_id = int(parts[1])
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
        await session.commit()

    await message.answer("Workflow steps cleared successfully.")
