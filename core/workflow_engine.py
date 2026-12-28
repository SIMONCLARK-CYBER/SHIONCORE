
import asyncio
import math
import logging

from aiogram.exceptions import TelegramAPIError

logger = logging.getLogger("SHION_CORE.workflow_engine")

MAX_STEPS = 20
MAX_MESSAGE_LENGTH = 4000
MAX_DELAY = 10


class WorkflowExecutionError(Exception):
    pass


def validate_workflow(definition):
    if not isinstance(definition, dict):
        raise WorkflowExecutionError("Invalid workflow definition.")

    steps = definition.get("steps")

    if not isinstance(steps, list):
        raise WorkflowExecutionError("Workflow steps must be a list.")

    if len(steps) > MAX_STEPS:
        raise WorkflowExecutionError("Too many workflow steps.")

    for index, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            raise WorkflowExecutionError(
                f"Step {index} is invalid."
            )

        step_type = step.get("type")

        if step_type == "send_message":
            text = step.get("text")

            if not isinstance(text, str) or not text.strip():
                raise WorkflowExecutionError(
                    f"Step {index}: message cannot be empty."
                )

            if len(text) > MAX_MESSAGE_LENGTH:
                raise WorkflowExecutionError(
                    f"Step {index}: message is too long."
                )

        elif step_type == "delay":
            seconds = step.get("seconds")

            if (
                isinstance(seconds, bool)
                or not isinstance(seconds, (int, float))
                or not math.isfinite(seconds)
                or seconds < 0
                or seconds > MAX_DELAY
            ):
                raise WorkflowExecutionError(
                    f"Step {index}: invalid delay."
                )

        else:
            raise WorkflowExecutionError(
                f"Step {index}: unknown step type."
            )

    return True


async def execute_workflow(bot, chat_id, definition):
    if bot is None:
        raise WorkflowExecutionError("Bot is unavailable.")

    if (
        isinstance(chat_id, bool)
        or not isinstance(chat_id, int)
        or chat_id == 0
    ):
        raise WorkflowExecutionError("Invalid chat ID.")

    validate_workflow(definition)

    steps = definition["steps"]

    if not steps:
        raise WorkflowExecutionError("Workflow has no steps.")

    try:
        for index, step in enumerate(steps, start=1):
            step_type = step["type"]

            if step_type == "send_message":
                await bot.send_message(
                    chat_id=chat_id,
                    text=step["text"],
                )

            elif step_type == "delay":
                await asyncio.sleep(step["seconds"])

    except asyncio.CancelledError:
        logger.warning(
            "Workflow execution cancelled for chat_id=%s",
            chat_id,
        )
        raise

    except TelegramAPIError as error:
        logger.exception(
            "Telegram API error during workflow execution."
        )
        raise WorkflowExecutionError(
            "Telegram could not deliver a workflow message."
        ) from error

    except Exception as error:
        logger.exception(
            "Unexpected workflow execution error."
        )
        raise WorkflowExecutionError(
            "Unexpected workflow execution failure."
        ) from error

    return True
