
from aiogram.types import BotCommand


WORKFLOW_COMMANDS = [
    BotCommand(
        command="workflow_create",
        description="Create a workflow",
    ),
    BotCommand(
        command="workflows",
        description="Show your workflows",
    ),
    BotCommand(
        command="workflow_add_message",
        description="Add a message step",
    ),
    BotCommand(
        command="workflow_add_delay",
        description="Add a delay step",
    ),
    BotCommand(
        command="workflow_steps",
        description="Show workflow steps",
    ),
    BotCommand(
        command="workflow_clear_steps",
        description="Clear workflow steps",
    ),
    BotCommand(
        command="workflow_enable",
        description="Enable a workflow",
    ),
    BotCommand(
        command="workflow_disable",
        description="Disable a workflow",
    ),
    BotCommand(
        command="workflow_run",
        description="Run a workflow",
    ),
    BotCommand(
        command="workflow_schedule",
        description="Schedule a workflow",
    ),
    BotCommand(
        command="workflow_unschedule",
        description="Cancel workflow schedule",
    ),
    BotCommand(
        command="workflow_delete",
        description="Delete a workflow",
    ),
]


async def register_workflow_commands(bot):
    await bot.set_my_commands(WORKFLOW_COMMANDS)
