
import logging
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    DateTime,
    Integer,
    String,
    select,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from database.database import SessionLocal
from database.models import Base


logger = logging.getLogger("SHION_CORE.music_history")


class MusicDownload(Base):
    __tablename__ = "music_downloads"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        index=True,
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    artist: Mapped[str] = mapped_column(
        String(255),
        default="Unknown Artist",
    )

    source: Mapped[str] = mapped_column(
        String(100),
        default="direct",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


async def record_download(
    user_id: int,
    title: str,
    artist: str = "Unknown Artist",
    source: str = "direct",
) -> bool:
    try:
        async with SessionLocal() as session:
            record = MusicDownload(
                user_id=user_id,
                title=title[:255],
                artist=artist[:255],
                source=source[:100],
            )

            session.add(record)
            await session.commit()

        return True

    except Exception:
        logger.exception("Could not save music download history")
        return False


async def get_download_history(
    user_id: int,
    limit: int = 10,
) -> list[MusicDownload]:
    limit = max(1, min(limit, 50))

    async with SessionLocal() as session:
        result = await session.execute(
            select(MusicDownload)
            .where(MusicDownload.user_id == user_id)
            .order_by(desc(MusicDownload.created_at))
            .limit(limit)
        )

        return list(result.scalars().all())
