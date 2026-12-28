from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from database.database import SessionLocal
from database.models import User, GraphNode, GraphEdge

router = Router(name="graph")


async def get_user(session, message):
    result = await session.execute(
        select(User).where(
            User.telegram_id == message.from_user.id
        )
    )
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        session.add(user)
        await session.flush()

    return user


@router.message(Command("node"))
async def add_node(message: Message):
    name = message.text.partition(" ")[2].strip()

    if not name or len(name) > 150:
        await message.answer("Usage: /node Node name")
        return

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)

            result = await session.execute(
                select(GraphNode).where(
                    GraphNode.user_id == user.id,
                    GraphNode.name == name,
                )
            )

            if result.scalar_one_or_none():
                await message.answer("Node already exists.")
                return

            session.add(
                GraphNode(user_id=user.id, name=name)
            )

    await message.answer(f"Node created: <b>{name}</b>")


@router.message(Command("connect"))
async def connect_nodes(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) < 3:
        await message.answer(
            "Usage: /connect FirstNode SecondNode"
        )
        return

    source_name, target_name = parts[1], parts[2]

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)

            result = await session.execute(
                select(GraphNode).where(
                    GraphNode.user_id == user.id,
                    GraphNode.name.in_(
                        [source_name, target_name]
                    ),
                )
            )
            nodes = {node.name: node for node in result.scalars()}

            if source_name not in nodes or target_name not in nodes:
                await message.answer(
                    "Both nodes must exist. Use /node first."
                )
                return

            session.add(
                GraphEdge(
                    user_id=user.id,
                    source_id=nodes[source_name].id,
                    target_id=nodes[target_name].id,
                    relation="related",
                )
            )

    await message.answer(
        f"Connected: {source_name} → {target_name}"
    )


@router.message(Command("graph"))
async def show_graph(message: Message):
    async with SessionLocal() as session:
        user = await get_user(session, message)

        nodes_result = await session.execute(
            select(GraphNode).where(
                GraphNode.user_id == user.id
            )
        )
        nodes = nodes_result.scalars().all()

        edges_result = await session.execute(
            select(GraphEdge).where(
                GraphEdge.user_id == user.id
            )
        )
        edges = edges_result.scalars().all()

    if not nodes:
        await message.answer(
            "Graph is empty. Add a node with /node."
        )
        return

    lines = ["<b>YOUR KNOWLEDGE GRAPH</b>\n"]

    for node in nodes:
        lines.append(f"• {node.name}")

    lines.append("\n<b>CONNECTIONS</b>")

    if edges:
        node_map = {node.id: node.name for node in nodes}

        for edge in edges:
            lines.append(
                f"• {node_map.get(edge.source_id, '?')} "
                f"→ {node_map.get(edge.target_id, '?')}"
            )
    else:
        lines.append("No connections yet.")

    await message.answer("\n".join(lines))


@router.message(Command("graph_help"))
async def graph_help(message: Message):
    await message.answer(
        "<b>GRAPH MODULE</b>\n\n"
        "/node Name — Create a node\n"
        "/connect First Second — Connect nodes\n"
        "/graph — Display your graph"
    )