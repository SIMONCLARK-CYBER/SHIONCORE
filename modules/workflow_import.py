import copy
import html
import json

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from database.database import SessionLocal
from database.models import Workflow
from core.users import get_internal_user_id
from core.workflow_engine import validate_workflow

router = Router(name="workflow_import")

MAX_IMPORT_SIZE = 100_000


@router.message(Command("workflow_import"))
async def workflow_import(message: Message):
    document = message.document

    if document is None:
        await message.answer(
            "Send a JSON file with this command:\n"
            "/workflow_import"
        )
        return

    if not document.file_name or not document.file_name.lower().endswith(".json"):
        await message.answer("Only JSON files are accepted.")
        return

    if document.file_size and document.file_size > MAX_IMPORT_SIZE:
        await message.answer("File is too large. Maximum size is 100 KB.")
        return

    try:
        file = await message.bot.get_file(document.file_id)
        stream = await message.bot.download_file(file.file_path)

        raw = stream.read()
        if len(raw) > MAX_IMPORT_SIZE:
            await message.answer("File is too large.")
            return

        data = json.loads(raw.decode("utf-8"))

    except (UnicodeDecodeError, json.JSONDecodeError, OSError, AttributeError):
        await message.answer("Invalid JSON file.")
        return

    if not isinstance(data, dict):
        await message.answer("Invalid workflow format.")
        return

    name = data.get("name")
    definition = data.get("definition")

    if not isinstance(name, str) or not name.strip():
        await message.answer("Workflow name is missing.")
        return

    name = name.strip()

    if len(name) > 150:
        await message.answer("Workflow name is too long.")
        return

    if not isinstance(definition, dict):
        await message.answer("Workflow definition is invalid.")
        return

    try:
        validate_workflow(definition)
    except Exception as error:
        await message.answer(
            f"Workflow validation failed: {str(error)[:500]}",
            parse_mode=None,
        )
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = Workflow(
            user_id=user_id,
            name=name,
            definition=copy.deepcopy(definition),
            enabled=False,
            chat_id=None,
            scheduled_at=None,
            last_run_at=None,
        )

        session.add(workflow)
        await session.commit()
        await session.refresh(workflow)

        workflow_id = workflow.id

    await message.answer(
        "<b>Workflow imported successfully.</b>\n"
        f"ID: <code>{workflow_id}</code>\n"
        f"Name: {html.escape(name)}\n"
        "Status: Disabled",
        parse_mode="HTML",
    )
