from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router(name="agents")


AGENTS = {
    "analyst": "Analyzes information and identifies patterns.",
    "researcher": "Structures research questions and findings.",
    "writer": "Helps organize and improve written content.",
    "planner": "Breaks projects into actionable steps.",
    "coder": "Helps explain and review programming code.",
}


@router.message(Command("agents"))
async def list_agents(message: Message):
    lines = ["<b>SHION AGENTS</b>\n"]

    for name, description in AGENTS.items():
        lines.append(f"<b>{name}</b>\n{description}\n")

    lines.append("Use: /agent analyst Your task")

    await message.answer("\n".join(lines))


@router.message(Command("agent"))
async def run_agent(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) < 3:
        await message.answer(
            "Usage: /agent analyst Your task"
        )
        return

    agent_name, task = parts[1].lower(), parts[2].strip()

    if agent_name not in AGENTS:
        await message.answer(
            "Unknown agent. Use /agents to see available agents."
        )
        return

    await message.answer(
        f"<b>{agent_name.upper()} AGENT</b>\n\n"
        f"{AGENTS[agent_name]}\n\n"
        "<i>AI provider is not connected yet. "
        "Your task has not been processed by an AI model.</i>"
    )