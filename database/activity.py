
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Integer,
    String,
    DateTime,
    Text,
    select,
)
from sqlalchemy.orm import Mapped, mapped_column

from database.database import SessionLocal
from database.models import Base


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        index=True,
        nullable=False,
    )
    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    details: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


async def log_activity(
    telegram_id: int,
    action: str,
    details: str | None = None,
):
    async with SessionLocal() as session:
        session.add(
            ActivityLog(
                telegram_id=telegram_id,
                action=action,
                details=details,
            )
        )
        await session.commit()


async def get_recent_activities(limit: int = 20):
    async with SessionLocal() as session:
        result = await session.scalars(
            select(ActivityLog)
            .order_by(ActivityLog.id.desc())
            .limit(limit)
        )
        return result.all()
