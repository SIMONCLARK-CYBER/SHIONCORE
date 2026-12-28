
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from collections import defaultdict

router = Router()

graph_data = defaultdict(set)


@router.message(Command("connect"))
async def connect_nodes(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) != 3:
        await message.answer(
            "Usage: /connect NODE1 NODE2"
        )
        return

    node1, node2 = parts[1], parts[2]

    graph_data[node1].add(node2)
    graph_data[node2].add(node1)

    await message.answer(
        f"Connection created:\n{node1} ↔ {node2}"
    )


@router.message(Command("graph"))
async def show_graph(message: Message):
    if not graph_data:
        await message.answer("Graph is empty.")
        return

    output = []

    for node, connections in graph_data.items():
        output.append(
            f"{node}: {', '.join(sorted(connections))}"
        )

    await message.answer("SHION GRAPH\n\n" + "\n".join(output))
