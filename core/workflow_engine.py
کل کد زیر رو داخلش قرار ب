
import asyncio
import logging

from aiogram import Bot

logger = logging.getLogger("SHION_CORE.workflow")


class WorkflowExecutionError(Exception):
    pass


async def execute_workflow(
    bot: Bot,
    chat_id: int,
    definition: dict,
):
    if not isinstance(definition, dict):
        raise WorkflowExecutionError("Invalid workflow definition.")

    steps = definition.get("steps", [])

    if not isinstance(steps, list) or not steps:
        raise WorkflowExecutionError("Workflow has no steps.")

    if len(steps) > 20:
        raise WorkflowExecutionError("Maximum 20 steps allowed.")

    completed = 0

    for index, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            raise WorkflowExecutionError(
                f"Invalid step at position {index}."
            )

        step_type = step.get("type")

        if step_type == "send_message":
            message_text = step.get("text")

            if not isinstance(message_text, str) or not message_text.strip():
                raise WorkflowExecutionError(
                    f"Step {index}: message text is empty."
                )

            if len(message_text) > 4000:
                raise WorkflowExecutionError(
                    f"Step {index}: message is too long."
                )

            await bot.send_message(
                chat_id=chat_id,
                text=message_text,
            )

        elif step_type == "delay":
            seconds = step.get("seconds", 1)

            if (
                not isinstance(seconds, (int, float))
                or isinstance(seconds, bool)
                or seconds < 0
                or seconds > 10
            ):
                raise WorkflowExecutionError(
                    f"Step {index}: delay must be between 0 and 10 seconds."
                )

            await asyncio.sleep(seconds)

        else:
            raise WorkflowExecutionError(
                f"Step {index}: unsupported action."
            )

        completed += 1

    logger.info(
        "Workflow completed: chat_id=%s steps=%s",
        chat_id,
        completed,
    )

    return completed
