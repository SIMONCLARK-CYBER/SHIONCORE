import logging
from collections import deque

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.config import settings

router = Router(name="error_monitor")

ERRORS = deque(maxlen=30)


class ShionErrorHandler(logging.Handler):
    def emit(self, record):
        try:
            ERRORS.append(
                self.format(record)
            )
        except Exception:
            pass


error_handler = ShionErrorHandler()
error_handler.setLevel(logging.ERROR)
error_handler.setFormatter(
    logging.Formatter(
        "%(asctime)s | %(name)s | %(levelname)s | %(message)s"
    )
)

logging.getLogger().addHandler(error_handler)


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


@router.message(Command("errors"))
async def show_errors(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    if not ERRORS:
        await message.answer("SHION CORE: No errors recorded.")
        return

    output = "SHION CORE — RECENT ERRORS\n\n"

    for index, error in enumerate(list(ERRORS)[-10:], 1):
        output += f"{index}. {error[:700]}\n\n"

    await message.answer(output[:4000])


@router.message(Command("errors_clear"))
async def clear_errors(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    count = len(ERRORS)
    ERRORS.clear()

    await message.answer(
        f"Error log cleared.\nRemoved entries: {count}"
    )