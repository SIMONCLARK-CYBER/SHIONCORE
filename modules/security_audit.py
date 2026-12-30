
from datetime import timezone

from aiogram import Router
from aiogram.types import Message

from core.security_core import (
    require_admin,
    get_audit_logs,
)


router = Router(name="security_audit")


@router.message(lambda message: message.text == "/security_audit")
async def security_audit_handler(message: Message):

    if not await require_admin(message):
        return

    records = await get_audit_logs(30)

    if not records:
        await message.answer(
            "No security audit events found."
        )
        return

    lines = ["<b>SHION SECURITY AUDIT</b>"]

    for record in records:
        timestamp = record.created_at

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(
                tzinfo=timezone.utc
            )

        timestamp = timestamp.strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )

        details = (
            record.details
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

        lines.append(
            f"\n<b>Event:</b> {record.event}\n"
            f"<b>User:</b> {record.user_id or 'System'}\n"
            f"<b>Time:</b> {timestamp}\n"
            f"<b>Details:</b> {details[:200]}"
        )

    output = "\n".join(lines)

    for start in range(0, len(output), 3900):
        await message.answer(output[start:start + 3900])
