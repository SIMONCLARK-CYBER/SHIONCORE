
import html

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from database.database import SessionLocal
from database.models import Workflow
from core.users import get_internal_user_id

router = Router(name="workflow_rename")


@router.message(Command("workflow_rename"))
async def workflow_rename(message: Message):
    parts = (message.text or "").split(maxsplit=2)

    if len(parts) != 3:
        await message.answer(
            "Usage:\n/workflow_rename WORKFLOW_ID NEW_NAME"
        )
        return

    if not parts[1].isdigit():
        await message.answer("Workflow ID must be a number.")
        return

    workflow_id = int(parts[1])
    new_name = parts[2].strip()

    if not new_name:
        await message.answer("Name cannot be empty.")
        return

    if len(new_name) > 150:
        await message.answer("Name is too long. Maximum: 150 characters.")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.execute(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )
        workflow = result.scalar_one_or_none()

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        workflow.name = new_name
        await session.commit()

    await message.answer(
        f"Workflow renamed to: <b>{html.escape(new_name)}</b>",
        parse_mode="HTML",
    )
