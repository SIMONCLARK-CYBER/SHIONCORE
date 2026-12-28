
from aiogram import Router

from modules.flow import router as flow_router

router = Router(name="shion_core")

router.include_router(flow_router)
