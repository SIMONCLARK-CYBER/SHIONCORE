import asyncio
import logging
import os
from pathlib import Path
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile
from sqlalchemy.engine import make_url

from app.config import settings


router = Router(name="backup_manager")
logger = logging.getLogger("SHION_CORE.backup")

BACKUP_TIMEOUT = 180
# سقف آپلود ربات در Bot API معمولی ۵۰ مگابایت است
MAX_BACKUP_SIZE = 49 * 1024 * 1024

backup_lock = asyncio.Lock()


def is_admin(message: Message) -> bool:
    return bool(
        message.from_user
        and message.from_user.id in settings.admins
    )


def get_database_config():
    url = make_url(settings.DATABASE_URL)

    if not url.drivername.startswith("postgresql"):
        raise ValueError("Only PostgreSQL is supported")

    if not url.database:
        raise ValueError("Database name is missing")

    env = os.environ.copy()

    if url.password:
        env["PGPASSWORD"] = url.password

    return {
        "host": url.host or "localhost",
        "port": str(url.port or 5432),
        "user": url.username or "",
        "database": url.database,
        "env": env,
    }


async def create_database_backup():
    config = get_database_config()

    backup_dir = Path(settings.STORAGE_PATH) / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )

    backup_path = backup_dir / f"shion_backup_{timestamp}.dump"

    command = [
        "pg_dump",
        "--format=custom",
        "--no-owner",
        "--no-acl",
        "--host", config["host"],
        "--port", config["port"],
        "--username", config["user"],
        "--dbname", config["database"],
        "--file", str(backup_path),
    ]

    process = None

    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            env=config["env"],
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        _, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=BACKUP_TIMEOUT,
        )

        if process.returncode != 0:
            error = stderr.decode(
                "utf-8", errors="replace"
            )[-1500:]

            raise RuntimeError(
                error or "pg_dump failed"
            )

        if not backup_path.exists():
            raise RuntimeError("Backup file was not created")

        size = backup_path.stat().st_size

        if size <= 0:
            raise RuntimeError("Backup file is empty")

        if size > MAX_BACKUP_SIZE:
            raise RuntimeError(
                "Backup exceeds the configured upload limit"
            )

        return backup_path

    except asyncio.TimeoutError:
        if process and process.returncode is None:
            process.kill()
            await process.wait()

        backup_path.unlink(missing_ok=True)
        raise RuntimeError("Database backup timed out")

    except Exception:
        backup_path.unlink(missing_ok=True)
        raise


async def send_backup(message: Message):
    status = await message.answer(
        "Creating PostgreSQL backup..."
    )

    backup_path = None

    try:
        backup_path = await create_database_backup()

        document = FSInputFile(
            backup_path,
            filename=backup_path.name,
        )

        await message.answer_document(
            document=document,
            caption=(
                "SHION CORE PostgreSQL Backup\n"
                f"Size: {backup_path.stat().st_size:,} bytes\n"
                "Format: PostgreSQL custom dump"
            ),
        )

        await status.edit_text(
            "Database backup completed successfully."
        )

    except Exception:
        logger.exception("Database backup failed")

        await status.edit_text(
            "Backup failed. Check the server logs."
        )

    finally:
        if backup_path:
            backup_path.unlink(missing_ok=True)


@router.message(Command("backup"))
async def backup_handler(message: Message):
    if not is_admin(message):
        return

    # بکاپ کل دیتابیس هرگز نباید داخل گروه فرستاده شود
    if message.chat.type != "private":
        await message.answer("Use /backup in a private chat with the bot.")
        return

    if backup_lock.locked():
        await message.answer("A backup is already running.")
        return

    async with backup_lock:
        await send_backup(message)
