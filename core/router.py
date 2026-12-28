
from aiogram import Router

from modules.memory import router as memory_router
from modules.graph import router as graph_router
from modules.download import router as download_router
from modules.flow import router as flow_router
from modules.vault import router as vault_router
from modules.radar import router as radar_router
from modules.lab import router as lab_router
from modules.agents import router as agents_router
from modules.system import router as system_router

router = Router(name="modules")

for module_router in (
    system_router,
    memory_router,
    graph_router,
    download_router,
    flow_router,
    vault_router,
    radar_router,
    lab_router,
    agents_router,
):
    router.include_router(module_router)
