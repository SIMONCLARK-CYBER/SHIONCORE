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


class UserActivity(Base):
    __tablename__ = "user_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        index=True,
        nullable=False,
    )
    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    details: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


async def log_activity(
    user_id: int,
    action: str,
    details: str | None = None,
):
    async with SessionLocal() as session:
        session.add(
            UserActivity(
                user_id=user_id,
                action=action,
                details=details,
            )
        )
        await session.commit()


async def get_recent_activities(
    user_id: int,
    limit: int = 20,
):
    async with SessionLocal() as session:
        result = await session.scalars(
            select(UserActivity)
            .where(UserActivity.user_id == user_id)
            .order_by(UserActivity.created_at.desc())
            .limit(min(max(limit, 1), 100))
        )
        return result.all()