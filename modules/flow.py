
import asyncio
import html
import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, delete

from database.database import SessionLocal
from database.models import Workflow
from core.users import get_internal_user_id

router = Router(name="flow")
logger = logging.getLogger("SHION_CORE.flow")


async def find_workflow(workflow_id: int, user_id: int):
    async with SessionLocal() as session:
        return await session.scalar(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )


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
        f"Workflow created successfully.\nID: {workflow_id}\nName: {name}"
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

    lines = ["YOUR WORKFLOWS"]

    for item in workflows:
        status = "Enabled" if item.enabled else "Disabled"
        lines.append(
            f"\nID: {item.id}\nName: {item.name}\nStatus: {status}"
        )

    await message.answer("\n".join(lines))


@router.message(Command("workflow_add_message"))
async def add_message(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) < 3 or not parts[1].isdigit():
        await message.answer(
            "Usage: /workflow_add_message ID Your message"
        )
        return

    workflow_id = int(parts[1])
    content = parts[2].strip()

    if not content or len(content) > 4000:
        await message.answer("Message must contain 1 to 4000 characters.")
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

        steps.append({"type": "send_message", "text": content})
        workflow.definition = {**definition, "steps": steps}
        await session.commit()

    await message.answer(
        f"Message step added.\nWorkflow: {workflow_id}\nSteps: {len(steps)}"
    )


@router.message(Command("workflow_add_delay"))
async def add_delay(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) != 3 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_add_delay ID SECONDS")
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

        steps.append({"type": "delay", "seconds": seconds})
        workflow.definition = {**definition, "steps": steps}
        await session.commit()

    await message.answer(
        f"Delay step added.\nWorkflow: {workflow_id}\nSteps: {len(steps)}"
    )


@router.message(Command("workflow_steps"))
async def show_steps(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_steps ID")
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

        steps = (workflow.definition or {}).get("steps", [])

    if not steps:
        await message.answer("This workflow has no steps.")
        return

    lines = [f"WORKFLOW #{workflow_id}"]

    for index, step in enumerate(steps, 1):
        if step.get("type") == "send_message":
            lines.append(
                f"{index}. MESSAGE: {html.escape(step.get('text', ''))}"
            )
        elif step.get("type") == "delay":
            lines.append(
                f"{index}. DELAY: {step.get('seconds')} seconds"
            )

    await message.answer("\n".join(lines))


@router.message(Command("workflow_clear_steps"))
async def clear_steps(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_clear_steps ID")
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

    await message.answer("Workflow steps cleared.")


@router.message(Command("workflow_enable"))
async def enable_workflow(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_enable ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == int(parts[1]),
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        workflow.enabled = True
        await session.commit()

    await message.answer("Workflow enabled.")


@router.message(Command("workflow_disable"))
async def disable_workflow(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_disable ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == int(parts[1]),
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        workflow.enabled = False
        await session.commit()

    await message.answer("Workflow disabled.")


@router.message(Command("workflow_delete"))
async def delete_workflow(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_delete ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.execute(
            delete(Workflow).where(
                Workflow.id == int(parts[1]),
                Workflow.user_id == user_id,
            )
        )
        await session.commit()

    if result.rowcount:
        await message.answer("Workflow deleted.")
    else:
        await message.answer("Workflow not found.")


@router.message(Command("workflow_run"))
async def run_workflow(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_run ID")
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
        await message.answer("Workflow has no steps.")
        return

    completed = 0

    try:
        for step in steps:
            if step.get("type") == "send_message":
                await message.answer(step["text"])
            elif step.get("type") == "delay":
                await asyncio.sleep(step["seconds"])
            else:
                raise ValueError("Unsupported workflow step.")

            completed += 1

    except Exception:
        logger.exception("Workflow execution failed: %s", workflow_id)
        await message.answer("Workflow execution failed.")
        return

    await message.answer(
        f"Workflow completed successfully.\nSteps executed: {completed}"
    )
