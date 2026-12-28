
import logging
from datetime import datetime, timezone

from sqlalchemy import BigInteger, Integer, String, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from database.database import SessionLocal
from database.models import Base


logger = logging.getLogger("SHION_CORE.audit")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        index=True,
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


async def write_audit(
    action: str,
    user_id: int | None = None,
    details: str | None = None,
):
    if not action or len(action) > 100:
        raise ValueError("Invalid audit action")

    try:
        async with SessionLocal() as session:
            session.add(
                AuditLog(
                    user_id=user_id,
                    action=action,
                    details=details,
                )
            )
            await session.commit()

    except Exception:
        logger.exception("Failed to write audit log")
        raise


async def get_audit_logs(
    limit: int = 50,
):
    from sqlalchemy import select

    limit = min(max(limit, 1), 200)

    async with SessionLocal() as session:
        result = await session.scalars(
            select(AuditLog)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )

        return result.all()
