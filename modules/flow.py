
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()
workflows = {}


@router.message(Command("create_flow"))
async def create_flow(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2:
        await message.answer("Usage: /create_flow NAME")
        return

    name = parts[1]
    workflows.setdefault(message.from_user.id, []).append(name)

    await message.answer(f"Workflow created: {name}")


@router.message(Command("flows"))
async def list_flows(message: Message):
    items = workflows.get(message.from_user.id, [])

    if not items:
        await message.answer("No workflows found.")
        return

    await message.answer(
        "YOUR WORKFLOWS\n\n" + "\n".join(items)
    )
