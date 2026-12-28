
import asyncio

from aiogram import F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from sqlalchemy import select, delete

from app.bot import bot, dp
from core.router import router
from core.logger import setup_logger
from core.i18n import normalize_language, SUPPORTED_LANGUAGES, t
from core.redis import init_redis, close_redis
from database.database import init_db, close_db, SessionLocal
from database.models import User, GraphNode, GraphEdge


class GraphStates(StatesGroup):
    waiting_node_name = State()
    waiting_connection = State()
    waiting_delete_id = State()


MODULE_ACTIONS = {
    "graph": [
        "create_node",
        "connect_nodes",
        "show_graph",
        "delete_node",
    ],
    "download": ["download_help"],
    "memory": [
        "save_memory",
        "show_memories",
        "search_memory",
        "delete_memory",
    ],
    "flow": [
        "create_workflow",
        "show_workflows",
        "delete_workflow",
    ],
    "vault": [
        "save_item",
        "list_items",
        "read_item",
        "delete_item",
    ],
    "radar": [
        "radar_status",
        "add_alert",
        "show_alerts",
    ],
    "lab": [
        "generate_hash",
        "analyze_text",
    ],
    "agents": ["list_agents"],
}


PROMPTS = {
    "save_memory": "prompt_save",
    "search_memory": "prompt_memory_search",
    "delete_memory": "prompt_memory_delete",
    "create_workflow": "prompt_flow_create",
    "delete_workflow": "prompt_flow_delete",
    "save_item": "prompt_vault_save",
    "read_item": "prompt_vault_read",
    "delete_item": "prompt_vault_delete",
    "add_alert": "prompt_alert",
    "generate_hash": "prompt_hash",
    "analyze_text": "prompt_analyze",
}


async def get_user_language(telegram_user):
    detected = normalize_language(telegram_user.language_code)

    async with SessionLocal() as session:
        user = await session.scalar(
            select(User).where(
                User.telegram_id == telegram_user.id
            )
        )

        if user is None:
            user = User(
                telegram_id=telegram_user.id,
                username=telegram_user.username,
                first_name=telegram_user.first_name,
                language_code=detected,
                language_source="auto",
            )
            session.add(user)
            await session.commit()
            return detected

        if user.language_source == "auto":
            user.language_code = detected
            user.username = telegram_user.username
            user.first_name = telegram_user.first_name
            await session.commit()
            return detected

        return normalize_language(user.language_code)


async def save_user_language(telegram_id: int, language: str):
    async with SessionLocal() as session:
        user = await session.scalar(
            select(User).where(User.telegram_id == telegram_id)
        )

        if user is None:
            user = User(
                telegram_id=telegram_id,
                language_code=language,
                language_source="manual",
            )
            session.add(user)
        else:
            user.language_code = language
            user.language_source = "manual"

        await session.commit()


def main_menu(language: str):
    modules = list(MODULE_ACTIONS.keys())
    keyboard = []

    for index in range(0, len(modules), 2):
        keyboard.append([
            InlineKeyboardButton(
                text=t(language, modules[index]),
                callback_data=f"menu:{modules[index]}",
            ),
            InlineKeyboardButton(
                text=t(language, modules[index + 1]),
                callback_data=f"menu:{modules[index + 1]}",
            ),
        ])

    keyboard.append([
        InlineKeyboardButton(
            text=t(language, "status"),
            callback_data="menu:status",
        ),
        InlineKeyboardButton(
            text=t(language, "settings"),
            callback_data="menu:settings",
        ),
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def language_menu(current_language: str):
    keyboard = []
    languages = list(SUPPORTED_LANGUAGES.items())

    for index in range(0, len(languages), 2):
        row = []

        for code, name in languages[index:index + 2]:
            label = f"✓ {name}" if code == current_language else name
            row.append(
                InlineKeyboardButton(
                    text=label,
                    callback_data=f"lang:{code}",
                )
            )

        keyboard.append(row)

    keyboard.append([
        InlineKeyboardButton(
            text=t(current_language, "back"),
            callback_data="menu:home",
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def submenu(module: str, language: str):
    keyboard = []

    for action in MODULE_ACTIONS.get(module, []):
        keyboard.append([
            InlineKeyboardButton(
                text=t(language, action),
                callback_data=f"cmd:{action}",
            )
        ])

    keyboard.append([
        InlineKeyboardButton(
            text=t(language, "back"),
            callback_data="menu:home",
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


async def show_graph_nodes(message: Message, language: str):
    async with SessionLocal() as session:
        result = await session.scalars(
            select(GraphNode)
            .where(GraphNode.user_id == message.from_user.id)
            .order_by(GraphNode.id.desc())
            .limit(50)
        )
        nodes = result.all()

    if not nodes:
        await message.answer("No graph nodes found.")
        return

    lines = ["<b>GRAPH NODES</b>"]

    for node in nodes:
        lines.append(f"ID: {node.id} | {node.name}")

    await message.answer("\n".join(lines))


async def process_graph_input(message: Message, state: FSMContext):
    current_state = await state.get_state()

    if not message.text:
        await message.answer("Please send text.")
        return

    language = await get_user_language(message.from_user)
    value = message.text.strip()

    if current_state == GraphStates.waiting_node_name.state:
        if not value or len(value) > 150:
            await message.answer("Node name must be 1 to 150 characters.")
            return

        async with SessionLocal() as session:
            existing = await session.scalar(
                select(GraphNode).where(
                    GraphNode.user_id == message.from_user.id,
                    GraphNode.name == value,
                )
            )

            if existing:
                await message.answer("This node already exists.")
                await state.clear()
                return

            node = GraphNode(
                user_id=message.from_user.id,
                name=value,
                node_type="general",
            )
            session.add(node)
            await session.commit()
            await session.refresh(node)
            node_id = node.id

        await state.clear()
        await message.answer(
            f"Node created successfully.\nID: {node_id}\nName: {value}"
        )
        return

    if current_state == GraphStates.waiting_connection.state:
        parts = value.split()

        if len(parts) != 2 or not all(x.isdigit() for x in parts):
            await message.answer("Send two numeric node IDs, separated by a space.")
            return

        source_id, target_id = map(int, parts)

        if source_id == target_id:
            await message.answer("A node cannot connect to itself.")
            return

        async with SessionLocal() as session:
            result = await session.scalars(
                select(GraphNode).where(
                    GraphNode.user_id == message.from_user.id,
                    GraphNode.id.in_([source_id, target_id]),
                )
            )

            if len(result.all()) != 2:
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

        await state.clear()
        await message.answer(
            f"Connection created: {source_id} → {target_id}"
        )
        return

    if current_state == GraphStates.waiting_delete_id.state:
        if not value.isdigit():
            await message.answer("Send a numeric node ID.")
            return

        node_id = int(value)

        async with SessionLocal() as session:
            node = await session.scalar(
                select(GraphNode).where(
                    GraphNode.id == node_id,
                    GraphNode.user_id == message.from_user.id,
                )
            )

            if node is None:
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

        await state.clear()
        await message.answer("Node deleted successfully.")


async def main():
    setup_logger()

    dp.storage = MemoryStorage()

    await init_db()
    await init_redis()

    dp.include_router(router)

    @dp.message(CommandStart())
    async def start_handler(message: Message):
        language = await get_user_language(message.from_user)

        await message.answer(
            f"<b>SHION CORE</b>\n\n"
            f"{t(language, 'welcome')}\n\n"
            f"{t(language, 'select_module')}",
            reply_markup=main_menu(language),
        )

    @dp.callback_query(F.data == "menu:settings")
    async def settings_handler(callback: CallbackQuery):
        language = await get_user_language(callback.from_user)

        await callback.message.edit_text(
            t(language, "choose_language"),
            reply_markup=language_menu(language),
        )
        await callback.answer()

    @dp.callback_query(F.data.startswith("lang:"))
    async def language_handler(callback: CallbackQuery):
        language = callback.data.split(":", 1)[1]

        if language not in SUPPORTED_LANGUAGES:
            await callback.answer("Invalid language.", show_alert=True)
            return

        await save_user_language(callback.from_user.id, language)

        await callback.message.edit_text(
            f"{t(language, 'language_changed')}\n\n"
            f"{t(language, 'select_module')}",
            reply_markup=main_menu(language),
        )
        await callback.answer()

    @dp.callback_query(F.data == "menu:home")
    async def home_handler(callback: CallbackQuery):
        language = await get_user_language(callback.from_user)

        await callback.message.edit_text(
            f"<b>SHION CORE</b>\n\n"
            f"{t(language, 'welcome')}\n\n"
            f"{t(language, 'select_module')}",
            reply_markup=main_menu(language),
        )
        await callback.answer()

    @dp.callback_query(F.data == "menu:status")
    async def status_handler(callback: CallbackQuery):
        language = await get_user_language(callback.from_user)

        await callback.message.edit_text(
            f"<b>{t(language, 'status')}</b>\n\nSHION CORE: ONLINE",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[
                    InlineKeyboardButton(
                        text=t(language, "back"),
                        callback_data="menu:home",
                    )
                ]]
            ),
        )
        await callback.answer()

    @dp.callback_query(F.data.startswith("menu:"))
    async def module_handler(callback: CallbackQuery):
        language = await get_user_language(callback.from_user)
        module = callback.data.split(":", 1)[1]

        if module not in MODULE_ACTIONS:
            await callback.answer("Unknown module.", show_alert=True)
            return

        await callback.message.edit_text(
            f"<b>{t(language, module)}</b>\n\n"
            f"{t(language, 'select_action')}",
            reply_markup=submenu(module, language),
        )
        await callback.answer()

    @dp.callback_query(F.data.startswith("cmd:"))
    async def command_handler(
        callback: CallbackQuery,
        state: FSMContext,
    ):
        language = await get_user_language(callback.from_user)
        action = callback.data.split(":", 1)[1]

        if action == "create_node":
            await state.set_state(GraphStates.waiting_node_name)
            await callback.message.answer(t(language, "prompt_node"))

        elif action == "connect_nodes":
            await state.set_state(GraphStates.waiting_connection)
            await callback.message.answer(t(language, "prompt_connect"))

        elif action == "show_graph":
            await show_graph_nodes(callback.message, language)

        elif action == "delete_node":
            await state.set_state(GraphStates.waiting_delete_id)
            await callback.message.answer(t(language, "prompt_node_delete"))

        else:
            prompt_key = PROMPTS.get(action)

            if prompt_key:
                await callback.message.answer(t(language, prompt_key))
            elif action == "download_help":
                await callback.message.answer(t(language, "download_help"))
            else:
                await callback.message.answer("This action is not connected yet.")

        await callback.answer()

    @dp.message(GraphStates.waiting_node_name)
    @dp.message(GraphStates.waiting_connection)
    @dp.message(GraphStates.waiting_delete_id)
    async def graph_input_handler(message: Message, state: FSMContext):
        await process_graph_input(message, state)

    try:
        await dp.start_polling(bot)
    finally:
        await close_redis()
        await close_db()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
