
from sqlalchemy import select

from app.config import settings
from database.database import SessionLocal
from database.models import User
from core.i18n import normalize_language


async def get_internal_user_id(telegram_user) -> int:
    async with SessionLocal() as session:
        user = await session.scalar(
            select(User).where(
                User.telegram_id == telegram_user.id
            )
        )

        if user is None:
            user = User(
                telegram_id=telegram_user.id,
                username=telegram_user.username,
                first_name=telegram_user.first_name,
                language_code=normalize_language(
                    telegram_user.language_code
                ),
                language_source="auto",
            )
            session.add(user)
            await session.flush()
            user_id = user.id
            await session.commit()
            return user_id

        changed = False

        if user.username != telegram_user.username:
            user.username = telegram_user.username
            changed = True

        if user.first_name != telegram_user.first_name:
            user.first_name = telegram_user.first_name
            changed = True

        if changed:
            await session.commit()

        return user.id
