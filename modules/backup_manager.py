import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal

router = Router(name="backup_manager")
logger = logging.getLogger("SHION_CORE.backup")

BACKUP_DIR = Path(settings.STORAGE_PATH) / "backups"
MAX_BACKUPS = 10


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


@router.message(Command("backup"))
async def create_backup(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    try:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)

        async with SessionLocal() as session:
            result = await session.execute(text("""
                SELECT user_id, username, first_name,
                       is_blocked, created_at, updated_at
                FROM shion_managed_users
                ORDER BY user_id
            """))

            users = [
                {
                    "user_id": row.user_id,
                    "username": row.username,
                    "first_name": row.first_name,
                    "is_blocked": row.is_blocked,
                    "created_at": row.created_at.isoformat(),
                    "updated_at": row.updated_at.isoformat(),
                }
                for row in result
            ]

        backup = {
            "backup_version": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "data": {
                "users": users,
            },
        }

        filename = (
            "shion_backup_"
            + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            + ".json"
        )

        path = BACKUP_DIR / filename

        path.write_text(
            json.dumps(backup, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        files = sorted(
            BACKUP_DIR.glob("shion_backup_*.json"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )

        for old_file in files[MAX_BACKUPS:]:
            old_file.unlink(missing_ok=True)

        await message.answer_document(
            document=path,
            caption=f"SHION CORE BACKUP\nUsers: {len(users)}",
        )

    except Exception:
        logger.exception("Backup creation failed")
        await message.answer("Backup failed. Check Railway logs.")


@router.message(Command("backup_list"))
async def backup_list(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    files = sorted(
        BACKUP_DIR.glob("shion_backup_*.json"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )

    if not files:
        await message.answer("No backups found.")
        return

    report = "SHION CORE BACKUPS\n\n"

    for file in files[:10]:
        report += f"{file.name} | {file.stat().st_size} bytes\n"

    await message.answer(report[:4000])