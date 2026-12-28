
import copy

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from database.database import SessionLocal
from database.models import Workflow
from core.users import get_internal_user_id

router = Router(name="workflow_duplicate")


@router.message(Command("workflow_duplicate"))
async def workflow_duplicate(message: Message):
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer(
            "Usage:\n/workflow_duplicate WORKFLOW_ID"
        )
        return

    workflow_id = int(parts[1])
    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.execute(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )
        original = result.scalar_one_or_none()

        if original is None:
            await message.answer("Workflow not found.")
            return

        duplicate = Workflow(
            user_id=original.user_id,
            name=f"{original.name} (Copy)",
            definition=copy.deepcopy(original.definition or {}),
            enabled=False,
            chat_id=None,
            scheduled_at=None,
            last_run_at=None,
        )

        session.add(duplicate)
        await session.commit()
        await session.refresh(duplicate)

        new_id = duplicate.id
        new_name = duplicate.name

    await message.answer(
        "<b>Workflow duplicated successfully.</b>\n"
        f"New ID: <code>{new_id}</code>\n"
        f"Name: {new_name}\n"
        "Status: Disabled",
        parse_mode="HTML",
    )
