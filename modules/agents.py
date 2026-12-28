
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

AGENTS = {
    "analyst": "Analyzes information and organizes findings.",
    "researcher": "Structures research tasks.",
    "planner": "Creates step-by-step plans.",
    "writer": "Helps organize written content."
}


@router.message(Command("agents"))
async def agents(message: Message):
    output = "\n".join(
        f"{name.upper()}: {description}"
        for name, description in AGENTS.items()
    )

    await message.answer("SHION AGENTS\n\n" + output)


@router.message(Command("agent"))
async def agent(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) < 3:
        await message.answer(
            "Usage: /agent analyst YOUR TEXT"
        )
        return

    name, content = parts[1], parts[2]

    if name not in AGENTS:
        await message.answer("Unknown agent.")
        return

    await message.answer(
        f"{name.upper()} received your task:\n\n{content}"
    )
