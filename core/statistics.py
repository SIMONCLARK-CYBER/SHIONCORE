from sqlalchemy import select, func

from database.database import SessionLocal
from database.models import (
    User,
    Memory,
    Workflow,
    GraphNode,
    VaultItem,
    RadarAlert,
    LabRecord,
)


async def get_system_statistics():
    async with SessionLocal() as session:
        async def count(model):
            result = await session.scalar(
                select(func.count()).select_from(model)
            )
            return result or 0

        return {
            "users": await count(User),
            "memories": await count(Memory),
            "workflows": await count(Workflow),
            "active_workflows": await session.scalar(
                select(func.count())
                .select_from(Workflow)
                .where(Workflow.enabled.is_(True))
            ) or 0,
            "graph_nodes": await count(GraphNode),
            "vault_items": await count(VaultItem),
            "radar_alerts": await count(RadarAlert),
            "lab_records": await count(LabRecord),
        }