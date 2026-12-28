
import json

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from database.database import SessionLocal
from database.models import Workflow
from core.users import get_internal_user_id

router = Router(name="workflow_export")


@router.message(Command("workflow_export"))
async def workflow_export(message: Message):
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer(
            "Usage:\n/workflow_export WORKFLOW_ID"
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
        workflow = result.scalar_one_or_none()

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        data = {
            "name": workflow.name,
            "definition": workflow.definition or {},
        }

    content = json.dumps(
        data,
        ensure_ascii=False,
        indent=2,
    )

    if len(content) > 4000:
        await message.answer(
            "Export is too large to send as a message."
        )
        return

    await message.answer(
        f"<pre>{content.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')}</pre>",
        parse_mode="HTML",
    )
