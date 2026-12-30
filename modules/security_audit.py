
import logging

from datetime import datetime, timezone

from aiogram import Router
from aiogram.types import Message
from sqlalchemy import (
    BigInteger,
    DateTime,
    Integer,
    String,
    Text,
    select,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from database.database import SessionLocal
from database.models import Base
from core.security_core import require_admin


router = Router(name="security_audit")
logger = logging.getLogger("SHION_CORE.audit")


class SecurityAuditLog(Base):
    __tablename__ = "shion_security_audit_logs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        index=True,
    )

    event: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    details: Mapped[str] = mapped_column(
        Text,
        default="",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


async def save_audit_event(
    event: str,
    user_id: int | None = None,
    details: str = "",
):
    async with SessionLocal() as session:
        record = SecurityAuditLog(
            event=event[:100],
            user_id=user_id,
            details=details[:2000],
        )

        session.add(record)
        await session.commit()


@router.message(lambda message: message.text == "/security_audit")
async def security_audit_handler(message: Message):
    if not await require_admin(message):
        return

    async with SessionLocal() as session:
        result = await session.scalars(
            select(SecurityAuditLog)
            .order_by(desc(SecurityAuditLog.id))
            .limit(30)
        )
        records = result.all()

    if not records:
        await message.answer("No security audit events found.")
        return

    lines = ["<b>SHION SECURITY AUDIT</b>"]

    for record in records:
        timestamp = record.created_at.strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        lines.append(
            f"\n<b>Event:</b> {record.event}\n"
            f"<b>User:</b> {record.user_id or 'System'}\n"
            f"<b>Time:</b> {timestamp}\n"
            f"<b>Details:</b> {record.details[:200]}"
        )

    await message.answer("\n".join(lines))
