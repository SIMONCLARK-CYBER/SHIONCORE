
import logging

from sqlalchemy import select, desc

from database.db import SessionLocal
from database.models import MusicDownload


logger = logging.getLogger("SHION_CORE.music_history")


async def record_download(
    user_id: int,
    title: str,
    artist: str,
    source: str = "direct",
) -> bool:
    try:
        async with SessionLocal() as session:
            record = MusicDownload(
                user_id=user_id,
                title=title[:200],
                artist=artist[:150],
                source=source[:50],
            )

            session.add(record)
            await session.commit()

        return True

    except Exception:
        logger.exception("Failed to record music download")
        return False


async def get_download_history(
    user_id: int,
    limit: int = 15,
) -> list[MusicDownload]:
    try:
        limit = max(1, min(int(limit), 50))

        async with SessionLocal() as session:
            result = await session.execute(
                select(MusicDownload)
                .where(MusicDownload.user_id == user_id)
                .order_by(desc(MusicDownload.created_at))
                .limit(limit)
            )

            return list(result.scalars().all())

    except Exception:
        logger.exception("Failed to retrieve music history")
        return []
