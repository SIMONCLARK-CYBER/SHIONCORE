
import asyncio
import logging
import math

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

logger = logging.getLogger("SHION_CORE.workflow")

MAX_STEPS = 20
MAX_MESSAGE_LENGTH = 4000
MAX_DELAY_SECONDS = 10


class WorkflowExecutionError(Exception):
    """Raised when a workflow definition cannot be executed."""


def validate_workflow(definition: dict) -> list[dict]:
    if not isinstance(definition, dict):
        raise WorkflowExecutionError(
            "Invalid workflow definition."
        )

    steps = definition.get("steps")

    if not isinstance(steps, list) or not steps:
        raise WorkflowExecutionError(
            "Workflow has no steps."
        )

    if len(steps) > MAX_STEPS:
        raise WorkflowExecutionError(
            f"Maximum {MAX_STEPS} steps allowed."
        )

    for index, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            raise WorkflowExecutionError(
                f"Invalid step at position {index}."
            )

        step_type = step.get("type")

        if step_type == "send_message":
            message_text = step.get("text")

            if (
                not isinstance(message_text, str)
                or not message_text.strip()
            ):
                raise WorkflowExecutionError(
                    f"Step {index}: message text is empty."
                )

            if len(message_text) > MAX_MESSAGE_LENGTH:
                raise WorkflowExecutionError(
                    f"Step {index}: message is too long."
                )

        elif step_type == "delay":
            seconds = step.get("seconds", 1)

            if (
                isinstance(seconds, bool)
                or not isinstance(seconds, (int, float))
                or not math.isfinite(seconds)
                or not 0 <= seconds <= MAX_DELAY_SECONDS
            ):
                raise WorkflowExecutionError(
                    f"Step {index}: delay must be between "
                    f"0 and {MAX_DELAY_SECONDS} seconds."
                )

        else:
            raise WorkflowExecutionError(
                f"Step {index}: unsupported action."
            )

    return steps


async def execute_workflow(
    bot: Bot,
    chat_id: int,
    definition: dict,
) -> int:
    if (
        isinstance(chat_id, bool)
        or not isinstance(chat_id, int)
        or chat_id == 0
    ):
        raise WorkflowExecutionError(
            "Invalid destination chat ID."
        )

    if bot is None:
        raise WorkflowExecutionError(
            "Bot instance is unavailable."
        )

    steps = validate_workflow(definition)

    completed = 0

    logger.info(
        "Workflow started: chat_id=%s total_steps=%s",
        chat_id,
        len(steps),
    )

    for index, step in enumerate(steps, start=1):
        step_type = step["type"]

        try:
            if step_type == "send_message":
                await bot.send_message(
                    chat_id=chat_id,
                    text=step["text"],
                )

            elif step_type == "delay":
                await asyncio.sleep(
                    step.get("seconds", 1)
                )

            completed += 1

        except asyncio.CancelledError:
            logger.warning(
                "Workflow cancelled: chat_id=%s step=%s",
                chat_id,
                index,
            )
            raise

        except TelegramAPIError as exc:
            logger.exception(
                "Telegram API error: chat_id=%s step=%s",
                chat_id,
                index,
            )
            raise WorkflowExecutionError(
                f"Step {index}: Telegram delivery failed."
            ) from exc

        except Exception as exc:
            logger.exception(
                "Workflow step failed: chat_id=%s step=%s",
                chat_id,
                index,
            )
            raise WorkflowExecutionError(
                f"Step {index}: execution failed."
            ) from exc

    logger.info(
        "Workflow completed: chat_id=%s steps=%s",
        chat_id,
        completed,
    )

    return completed
