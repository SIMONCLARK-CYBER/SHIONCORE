
from aiogram import Router

from modules.flow import router as flow_router
from core.workflow_commands import register_workflow_commands

router = Router(name="shion_core")

router.include_router(flow_router)

router.startup.register(register_workflow_commands)
