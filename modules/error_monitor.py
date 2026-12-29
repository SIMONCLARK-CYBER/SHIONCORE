import logging
from collections import deque
from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings

router = Router(name="error_monitor")
logger = logging.getLogger("SHION_CORE.error_monitor")

ERRORS = deque(maxlen=100)


class ErrorCapture(logging.Handler):
    def emit(self, record):
        try:
            ERRORS.append({
                "time": datetime.fromtimestamp(
                    record.created, timezone.utc
                ).strftime("%Y-%m-%d %H:%M:%S UTC"),
                "level": record.levelname,
                "message": self.format(record),
            })
        except Exception:
            self.handleError(record)


handler = ErrorCapture()
handler.setLevel(logging.ERROR)
handler.setFormatter(logging.Formatter("%(name)s: %(message)s"))
logging.getLogger().addHandler(handler)


@router.message(Command("errors"))
async def show_errors(message: Message):
    if not message.from_user or message.from_user.id not in settings.admins:
        await message.answer("دسترسی غیرمجاز.")
        return

    if not ERRORS:
        await message.answer("هیچ خطایی در حافظه ثبت نشده است.")
        return

    lines = ["SHION CORE — LAST ERRORS\n"]

    for item in list(ERRORS)[-10:]:
        lines.append(
            f"[{item['time']}]\n"
            f"{item['level']}: {item['message'][:500]}\n"
        )

    await message.answer("\n".join(lines)[:4000])


@router.message(Command("errors_clear"))
async def clear_errors(message: Message):
    if not message.from_user or message.from_user.id not in settings.admins:
        await message.answer("دسترسی غیرمجاز.")
        return

    ERRORS.clear()
    await message.answer("فهرست خطاهای حافظه پاک شد.")