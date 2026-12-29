import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal


router = Router(name="analytics")
logger = logging.getLogger("SHION_CORE.analytics")


CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS shion_managed_users (
    user_id BIGINT PRIMARY KEY,
    username VARCHAR(255),
    first_name VARCHAR(255),
    is_blocked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


@router.message(Command("analytics"))
async def analytics_command(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    try:
        async with SessionLocal() as session:
            await session.execute(text(CREATE_TABLE))

            result = await session.execute(text("""
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (
                        WHERE is_blocked = TRUE
                    ) AS blocked,
                    COUNT(*) FILTER (
                        WHERE is_blocked = FALSE
                    ) AS active,
                    COUNT(*) FILTER (
                        WHERE created_at >= NOW() - INTERVAL '24 hours'
                    ) AS today,
                    COUNT(*) FILTER (
                        WHERE created_at >= NOW() - INTERVAL '7 days'
                    ) AS last_week,
                    COUNT(*) FILTER (
                        WHERE created_at >= NOW() - INTERVAL '30 days'
                    ) AS last_month
                FROM shion_managed_users
            """))

            stats = result.mappings().one()

            daily_result = await session.execute(text("""
                SELECT
                    DATE(created_at) AS registration_date,
                    COUNT(*) AS total
                FROM shion_managed_users
                WHERE created_at >= NOW() - INTERVAL '7 days'
                GROUP BY DATE(created_at)
                ORDER BY registration_date DESC
            """))

            daily_stats = daily_result.mappings().all()

            await session.commit()

        report = (
            "SHION CORE ANALYTICS\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            "USER OVERVIEW\n\n"
            f"Total users: {stats['total']}\n"
            f"Active users: {stats['active']}\n"
            f"Blocked users: {stats['blocked']}\n\n"
            "USER GROWTH\n\n"
            f"Last 24 hours: {stats['today']}\n"
            f"Last 7 days: {stats['last_week']}\n"
            f"Last 30 days: {stats['last_month']}\n\n"
            "DAILY REGISTRATIONS (7 DAYS)\n\n"
        )

        if daily_stats:
            for item in daily_stats:
                report += (
                    f"{item['registration_date']}: "
                    f"{item['total']} users\n"
                )
        else:
            report += "No registration data available.\n"

        await message.answer(report[:4000])

    except Exception:
        logger.exception("Analytics command failed")
        await message.answer(
            "Analytics failed. Check Railway logs."
        )


@router.message(Command("analytics_users"))
async def analytics_users(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    try:
        async with SessionLocal() as session:
            await session.execute(text(CREATE_TABLE))

            result = await session.execute(text("""
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (
                        WHERE is_blocked = TRUE
                    ) AS blocked,
                    COUNT(*) FILTER (
                        WHERE is_blocked = FALSE
                    ) AS active
                FROM shion_managed_users
            """))

            stats = result.mappings().one()
            await session.commit()

        await message.answer(
            "USER ANALYTICS\n\n"
            f"Total: {stats['total']}\n"
            f"Active: {stats['active']}\n"
            f"Blocked: {stats['blocked']}"
        )

    except Exception:
        logger.exception("User analytics failed")
        await message.answer("Could not retrieve user analytics.")