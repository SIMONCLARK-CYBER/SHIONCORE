
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from sqlalchemy import select, delete

from database.database import SessionLocal
from database.models import Workflow
from core.users import get_internal_user_id


router = Router()


@router.message(Command("workflow_create"))
async def create_workflow(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].strip():
        await message.answer(
            "Usage:\n/workflow_create Workflow Name"
        )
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
            definition={},
            enabled=False,
        )

        session.add(workflow)
        await session.commit()
        await session.refresh(workflow)

        workflow_id = workflow.id

    await message.answer(
        f"Workflow created successfully.\n"
        f"ID: {workflow_id}\n"
        f"Name: {name}\n"
        f"Status: Disabled"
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

    for workflow in workflows:
        status = "Enabled" if workflow.enabled else "Disabled"

        lines.append(
            f"\nID: {workflow.id}\n"
            f"Name: {workflow.name}\n"
            f"Status: {status}"
        )

    await message.answer("\n".join(lines))


@router.message(Command("workflow_delete"))
async def delete_workflow(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].strip().isdigit():
        await message.answer(
            "Usage:\n/workflow_delete ID"
        )
        return

    workflow_id = int(parts[1].strip())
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
        await message.answer("Workflow deleted successfully.")
    else:
        await message.answer("Workflow not found.")
