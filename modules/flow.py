from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from database.database import SessionLocal
from database.models import User, Workflow

router = Router(name="flow")


async def get_user(session, message):
    result = await session.execute(
        select(User).where(
            User.telegram_id == message.from_user.id
        )
    )
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        session.add(user)
        await session.flush()

    return user


@router.message(Command("create_flow"))
async def create_flow(message: Message):
    name = message.text.partition(" ")[2].strip()

    if not name or len(name) > 150:
        await message.answer("Usage: /create_flow Workflow name")
        return

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)

            session.add(
                Workflow(
                    user_id=user.id,
                    name=name,
                    definition={"steps": []},
                    enabled=False,
                )
            )

    await message.answer(
        f"Workflow created: <b>{name}</b>\n"
        "It is saved but not active."
    )


@router.message(Command("flows"))
async def list_flows(message: Message):
    async with SessionLocal() as session:
        user = await get_user(session, message)

        result = await session.execute(
            select(Workflow)
            .where(Workflow.user_id == user.id)
            .order_by(Workflow.id.desc())
        )
        workflows = result.scalars().all()

    if not workflows:
        await message.answer("No workflows created.")
        return

    lines = ["<b>YOUR WORKFLOWS</b>\n"]

    for flow in workflows:
        status = "Enabled" if flow.enabled else "Disabled"
        lines.append(f"#{flow.id} — {flow.name} ({status})")

    await message.answer("\n".join(lines))


@router.message(Command("flow_help"))
async def flow_help(message: Message):
    await message.answer(
        "<b>FLOW MODULE</b>\n\n"
        "/create_flow Name — Create workflow\n"
        "/flows — List workflows"
    )