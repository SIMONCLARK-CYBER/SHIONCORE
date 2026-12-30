
import asyncio
import logging
import platform
import time
from collections import deque
from datetime import datetime

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from redis.asyncio import Redis
from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal


router = Router(name="admin_dashboard")

STARTED_AT = time.monotonic()
RECENT_ERRORS = deque(maxlen=20)


class RecentErrorHandler(logging.Handler):
    def emit(self, record):
        if record.levelno >= logging.ERROR:
            try:
                RECENT_ERRORS.append(
                    f"{datetime.now().strftime('%H:%M:%S')} "
                    f"{record.name}: {record.getMessage()}"
                )
            except Exception:
                pass


_error_handler = RecentErrorHandler()
_error_handler.setLevel(logging.ERROR)

if not any(
    isinstance(handler, RecentErrorHandler)
    for handler in logging.getLogger().handlers
):
    logging.getLogger().addHandler(_error_handler)


def admin_only(message: Message) -> bool:
    return bool(
        message.from_user
        and message.from_user.id in settings.admins
    )


def elapsed_time(seconds: float) -> str:
    seconds = int(seconds)
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)

    return f"{days}d {hours}h {minutes}m {seconds}s"


async def check_database() -> tuple[bool, str]:
    started = time.perf_counter()

    try:
        async with SessionLocal() as session:
            await asyncio.wait_for(
                session.execute(text("SELECT 1")),
                timeout=8,
            )

        latency = (time.perf_counter() - started) * 1000
        return True, f"{latency:.1f} ms"

    except Exception as exc:
        return False, type(exc).__name__


async def check_redis() -> tuple[bool, str]:
    client = Redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
    )

    started = time.perf_counter()

    try:
        await asyncio.wait_for(client.ping(), timeout=8)
        latency = (time.perf_counter() - started) * 1000
        return True, f"{latency:.1f} ms"

    except Exception as exc:
        return False, type(exc).__name__

    finally:
        await client.aclose()


async def check_telegram(message: Message) -> tuple[bool, str]:
    try:
        bot_info = await asyncio.wait_for(
            message.bot.get_me(),
            timeout=8,
        )
        return True, f"@{bot_info.username or 'unknown'}"

    except Exception as exc:
        return False, type(exc).__name__


def status_line(name: str, result: tuple[bool, str]) -> str:
    online, detail = result
    icon = "🟢" if online else "🔴"
    state = "ONLINE" if online else "OFFLINE"

    return f"{icon} <b>{name}:</b> {state} — <code>{detail}</code>"


@router.message(Command("admin_overview"))
async def admin_overview(message: Message):
    if not admin_only(message):
        return

    status_message = await message.answer(
        "⏳ <b>SHION CORE</b>\nChecking services..."
    )

    database_result, redis_result, telegram_result = await asyncio.gather(
        check_database(),
        check_redis(),
        check_telegram(message),
    )

    uptime = elapsed_time(time.monotonic() - STARTED_AT)
    error_count = len(RECENT_ERRORS)

    online_count = sum([
        database_result[0],
        redis_result[0],
        telegram_result[0],
    ])

    report = (
        "🛡 <b>SHION CORE — ADMIN OVERVIEW</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "<b>SERVICE STATUS</b>\n"
        f"{status_line('PostgreSQL', database_result)}\n"
        f"{status_line('Redis', redis_result)}\n"
        f"{status_line('Telegram API', telegram_result)}\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "<b>RUNTIME</b>\n"
        f"⏱ Uptime: <code>{uptime}</code>\n"
        f"🐍 Python: <code>{platform.python_version()}</code>\n"
        f"🖥 Platform: <code>{platform.system()}</code>\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "<b>ERROR MONITOR</b>\n"
        f"⚠️ Recent captured errors: <code>{error_count}</code>\n"
        f"📊 Services online: <code>{online_count}/3</code>\n"
    )

    if RECENT_ERRORS:
        last_error = (
            RECENT_ERRORS[-1]
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        report += "\n<b>LAST ERROR</b>\n"
        report += f"<code>{last_error[:700]}</code>\n"

    report += "\n━━━━━━━━━━━━━━━━━━"

    await status_message.edit_text(
        report,
        parse_mode="HTML",
    )


@router.message(Command("admin_errors"))
async def admin_errors(message: Message):
    if not admin_only(message):
        return

    if not RECENT_ERRORS:
        await message.answer(
            "🟢 <b>ERROR MONITOR</b>\n\n"
            "No errors have been captured in the current runtime.",
            parse_mode="HTML",
        )
        return

    lines = list(RECENT_ERRORS)[-10:]

    report = "⚠️ <b>RECENT ERRORS</b>\n\n"

    for index, error in enumerate(lines, start=1):
        safe_error = (
            error.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        report += f"{index}. <code>{safe_error[:500]}</code>\n\n"

    await message.answer(
        report,
        parse_mode="HTML",
    )


@router.message(Command("admin_errors_clear"))
async def admin_errors_clear(message: Message):
    if not admin_only(message):
        return

    RECENT_ERRORS.clear()

    await message.answer(
        "🧹 Captured errors have been cleared."
    )
