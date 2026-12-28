
from aiogram import Router

from core.error_handler import router as error_router
from core.activity_middleware import ActivityLoggingMiddleware

from modules.health import router as health_router
from modules.statistics import router as statistics_router
from modules.users import router as users_router
from modules.admin import router as admin_router
from modules.logs import router as logs_router

from modules.graph import router as graph_router
from modules.download import router as download_router
from modules.memory import router as memory_router
from modules.flow import router as flow_router
from modules.vault import router as vault_router
from modules.radar import router as radar_router
from modules.lab import router as lab_router
from modules.agents import router as agents_router
from modules.system import router as system_router


router = Router(name="shion_core")

# Automatic activity logging
activity_middleware = ActivityLoggingMiddleware()
router.message.outer_middleware(activity_middleware)
router.callback_query.outer_middleware(activity_middleware)

# Error handling
router.include_router(error_router)

# Admin modules
router.include_router(admin_router)
router.include_router(health_router)
router.include_router(statistics_router)
router.include_router(users_router)
router.include_router(logs_router)

# Main modules
router.include_router(graph_router)
router.include_router(download_router)
router.include_router(memory_router)
router.include_router(flow_router)
router.include_router(vault_router)
router.include_router(radar_router)
router.include_router(lab_router)
router.include_router(agents_router)
router.include_router(system_router)
