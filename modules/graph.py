
from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import Command

from sqlalchemy import select, delete

from database.database import SessionLocal
from database.models import GraphNode, GraphEdge


router = Router()


@router.message(Command("node"))
async def create_node(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2:
        await message.answer("Usage: /node NodeName")
        return

    name = parts[1].strip()

    if not name or len(name) > 150:
        await message.answer("Node name must be 1 to 150 characters.")
        return

    async with SessionLocal() as session:
        existing = await session.scalar(
            select(GraphNode).where(
                GraphNode.user_id == message.from_user.id,
                GraphNode.name == name,
            )
        )

        if existing:
            await message.answer("This node already exists.")
            return

        node = GraphNode(
            user_id=message.from_user.id,
            name=name,
            node_type="general",
        )

        session.add(node)
        await session.commit()
        await session.refresh(node)

    await message.answer(
        f"Node created successfully.\nID: {node.id}\nName: {node.name}"
    )


@router.message(Command("nodes"))
async def show_nodes(message: Message):
    async with SessionLocal() as session:
        result = await session.scalars(
            select(GraphNode)
            .where(GraphNode.user_id == message.from_user.id)
            .order_by(GraphNode.id.desc())
            .limit(50)
        )

        nodes = result.all()

    if not nodes:
        await message.answer("No nodes found.")
        return

    lines = ["<b>GRAPH NODES</b>"]

    for node in nodes:
        lines.append(f"• ID: {node.id} | {node.name}")

    await message.answer("\n".join(lines))


@router.message(Command("delete_node"))
async def delete_node(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: /delete_node NodeID")
        return

    node_id = int(parts[1])

    async with SessionLocal() as session:
        node = await session.scalar(
            select(GraphNode).where(
                GraphNode.id == node_id,
                GraphNode.user_id == message.from_user.id,
            )
        )

        if not node:
            await message.answer("Node not found.")
            return

        await session.execute(
            delete(GraphEdge).where(
                GraphEdge.user_id == message.from_user.id,
                (
                    (GraphEdge.source_id == node_id)
                    | (GraphEdge.target_id == node_id)
                ),
            )
        )

        await session.delete(node)
        await session.commit()

    await message.answer("Node deleted successfully.")


@router.message(Command("connect"))
async def connect_nodes(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) < 3:
        await message.answer(
            "Usage: /connect SourceNodeID TargetNodeID"
        )
        return

    if not parts[1].isdigit() or not parts[2].isdigit():
        await message.answer("Both node IDs must be numbers.")
        return

    source_id = int(parts[1])
    target_id = int(parts[2])

    if source_id == target_id:
        await message.answer("A node cannot connect to itself.")
        return

    async with SessionLocal() as session:
        nodes = await session.scalars(
            select(GraphNode).where(
                GraphNode.user_id == message.from_user.id,
                GraphNode.id.in_([source_id, target_id]),
            )
        )

        found = nodes.all()

        if len(found) != 2:
            await message.answer("One or both nodes were not found.")
            return

        edge = GraphEdge(
            user_id=message.from_user.id,
            source_id=source_id,
            target_id=target_id,
            relation="related",
        )

        session.add(edge)
        await session.commit()

    await message.answer(
        f"Connection created: {source_id} → {target_id}"
    )
