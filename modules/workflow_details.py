
import html
from datetime import timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from database.database import SessionLocal
from database.models import Workflow
from core.users import get_internal_user_id

router = Router(name="workflow_details")


@router.message(Command("workflow_info"))
async def workflow_info(message: Message):
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer(
            "Usage:\n/workflow_info WORKFLOW_ID"
        )
        return

    workflow_id = int(parts[1])
    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.execute(
            select(Workflow).where(
                Workflow.id == workflow_id,
                Workflow.user_id == user_id,
            )
        )
        workflow = result.scalar_one_or_none()

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        definition = workflow.definition or {}
        steps = definition.get("steps", [])

        status = "Enabled" if workflow.enabled else "Disabled"

        scheduled_at = "Not scheduled"
        if workflow.scheduled_at:
            scheduled_at = workflow.scheduled_at.strftime(
                "%Y-%m-%d %H:%M:%S %Z"
            )

        last_run = "Never"
        if workflow.last_run_at:
            last_run = workflow.last_run_at.strftime(
                "%Y-%m-%d %H:%M:%S %Z"
            )

        lines = [
            "<b>WORKFLOW DETAILS</b>",
            f"ID: <code>{workflow.id}</code>",
            f"Name: {html.escape(workflow.name)}",
            f"Status: {status}",
            f"Steps: {len(steps)}",
            f"Scheduled at: {html.escape(scheduled_at)}",
            f"Last run: {html.escape(last_run)}",
            "",
            "<b>STEPS</b>",
        ]

        if not steps:
            lines.append("No steps configured.")
        else:
            for index, step in enumerate(steps, start=1):
                if not isinstance(step, dict):
                    lines.append(f"{index}. Invalid step")
                    continue

                step_type = step.get("type", "unknown")

                if step_type == "send_message":
                    content = html.escape(
                        str(step.get("text", ""))[:300]
                    )
                    lines.append(
                        f"{index}. Message: {content}"
                    )
                elif step_type == "delay":
                    lines.append(
                        f"{index}. Delay: {step.get('seconds', '?')} seconds"
                    )
                else:
                    lines.append(
                        f"{index}. Unknown type: "
                        f"{html.escape(str(step_type))}"
                    )

        await message.answer(
            "\n".join(lines),
            parse_mode="HTML",
        )
