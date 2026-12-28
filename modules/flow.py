
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, delete

from database.database import SessionLocal
from database.models import User, Workflow

router = Router(name="flow")


async def get_user(session, message):
    result = await session.execute(
        select(User).where(User.telegram_id == message.from_user.id)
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
        await message.answer("Usage: /create_flow Name")
        return

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)
            flow = Workflow(
                user_id=user.id,
                name=name,
                definition={"steps": []},
                enabled=False,
            )
            session.add(flow)
            await session.flush()
            flow_id = flow.id

    await message.answer(f"Workflow created. ID: {flow_id}")


@router.message(Command("flows"))
async def list_flows(message: Message):
    async with SessionLocal() as session:
        user = await get_user(session, message)
        result = await session.execute(
            select(Workflow)
            .where(Workflow.user_id == user.id)
            .order_by(Workflow.id.desc())
        )
        items = result.scalars().all()

    if not items:
        await message.answer("No workflows found.")
        return

    lines = ["<b>YOUR WORKFLOWS</b>\n"]
    for item in items:
        status = "Enabled" if item.enabled else "Disabled"
        lines.append(f"#{item.id} — {item.name} ({status})")

    await message.answer("\n".join(lines))


@router.message(Command("flow_delete"))
async def delete_flow(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /flow_delete ID")
        return

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)
            result = await session.execute(
                delete(Workflow).where(
                    Workflow.id == int(parts[1]),
                    Workflow.user_id == user.id,
                )
            )

    await message.answer(
        "Workflow deleted." if result.rowcount else "Workflow not found."
    )


@router.message(Command("flow_help"))
async def flow_help(message: Message):
    await message.answer(
        "<b>FLOW MODULE</b>\n\n"
        "/create_flow Name — Create workflow\n"
        "/flows — List workflows\n"
        "/flow_delete ID — Delete workflow"
    )
