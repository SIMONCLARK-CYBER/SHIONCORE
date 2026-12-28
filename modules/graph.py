
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from sqlalchemy import select, delete

from database.database import SessionLocal
from database.models import GraphNode, GraphEdge
from core.users import get_internal_user_id


router = Router()


@router.message(Command("node"))
async def create_node(message: Message):
    name = message.text.partition(" ")[2].strip()

    if not name:
        await message.answer(
            "Usage: /node Node Name"
        )
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        existing = await session.scalar(
            select(GraphNode).where(
                GraphNode.user_id == user_id,
                GraphNode.name == name
            )
        )

        if existing:
            await message.answer("This node already exists.")
            return

        node = GraphNode(
            user_id=user_id,
            name=name,
            node_type="general"
        )

        session.add(node)
        await session.commit()
        await session.refresh(node)

        await message.answer(
            f"Node created successfully.\nID: {node.id}\nName: {node.name}"
        )


@router.message(Command("nodes"))
async def list_nodes(message: Message):
    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.scalars(
            select(GraphNode)
            .where(GraphNode.user_id == user_id)
            .order_by(GraphNode.id.desc())
            .limit(50)
        )

        nodes = result.all()

    if not nodes:
        await message.answer("Your graph is empty.")
        return

    lines = ["GRAPH NODES"]

    for node in nodes:
        lines.append(f"ID: {node.id} | {node.name}")

    await message.answer("\n".join(lines))


@router.message(Command("connect"))
async def connect_nodes(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) < 3:
        await message.answer(
            "Usage: /connect SOURCE_ID TARGET_ID"
        )
        return

    try:
        source_id = int(parts[1])
        target_id = int(parts[2])
    except ValueError:
        await message.answer("Node IDs must be numbers.")
        return

    if source_id == target_id:
        await message.answer("A node cannot connect to itself.")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        nodes = await session.scalars(
            select(GraphNode).where(
                GraphNode.user_id == user_id,
                GraphNode.id.in_([source_id, target_id])
            )
        )

        found_ids = {node.id for node in nodes.all()}

        if source_id not in found_ids or target_id not in found_ids:
            await message.answer(
                "One or both nodes were not found."
            )
            return

        edge = GraphEdge(
            user_id=user_id,
            source_id=source_id,
            target_id=target_id,
            relation="related"
        )

        session.add(edge)
        await session.commit()

    await message.answer(
        f"Connection created: {source_id} → {target_id}"
    )


@router.message(Command("delete_node"))
async def delete_node(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2:
        await message.answer("Usage: /delete_node NODE_ID")
        return

    try:
        node_id = int(parts[1])
    except ValueError:
        await message.answer("Node ID must be a number.")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        node = await session.scalar(
            select(GraphNode).where(
                GraphNode.id == node_id,
                GraphNode.user_id == user_id
            )
        )

        if node is None:
            await message.answer("Node not found.")
            return

        await session.execute(
            delete(GraphEdge).where(
                GraphEdge.user_id == user_id,
                (
                    (GraphEdge.source_id == node_id) |
                    (GraphEdge.target_id == node_id)
                )
            )
        )

        await session.delete(node)
        await session.commit()

    await message.answer("Node deleted successfully.")
