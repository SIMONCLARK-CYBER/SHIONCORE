from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from database.database import SessionLocal
from database.models import User, RadarAlert

router = Router(name="radar")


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


@router.message(Command("radar"))
async def radar_status(message: Message):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    await message.answer(
        "<b>SHION RADAR</b>\n\n"
        "Service: Online\n"
        f"UTC: {now}\n"
        "Alert engine: Not configured"
    )


@router.message(Command("alert_add"))
async def alert_add(message: Message):
    title = message.text.partition(" ")[2].strip()

    if not title or len(title) > 150:
        await message.answer("Usage: /alert_add Alert title")
        return

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)

            session.add(
                RadarAlert(
                    user_id=user.id,
                    title=title,
                    condition={"type": "manual"},
                    enabled=True,
                )
            )

    await message.answer(
        f"Alert saved: <b>{title}</b>\n"
        "Monitoring conditions must be configured separately."
    )


@router.message(Command("alerts"))
async def alerts_list(message: Message):
    async with SessionLocal() as session:
        user = await get_user(session, message)

        result = await session.execute(
            select(RadarAlert)
            .where(RadarAlert.user_id == user.id)
            .order_by(RadarAlert.id.desc())
        )
        alerts = result.scalars().all()

    if not alerts:
        await message.answer("No alerts saved.")
        return

    lines = ["<b>YOUR RADAR ALERTS</b>\n"]

    for alert in alerts:
        status = "Active" if alert.enabled else "Disabled"
        lines.append(f"#{alert.id} — {alert.title} ({status})")

    await message.answer("\n".join(lines))


@router.message(Command("radar_help"))
async def radar_help(message: Message):
    await message.answer(
        "<b>RADAR MODULE</b>\n\n"
        "/radar — System status\n"
        "/alert_add Title — Save an alert\n"
        "/alerts — List alerts"
    )