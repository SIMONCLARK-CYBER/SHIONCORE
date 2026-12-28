
import asyncio

from aiogram import F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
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
from core.users import get_internal_user_id
from core.activity_middleware import ActivityLoggingMiddleware
from core.workflow_engine import (
    execute_workflow,
    WorkflowExecutionError,
)
from core.workflow_scheduler import (
    start_scheduler,
    stop_scheduler,
)
from core.task_manager import stop_all_tasks

from database.database import init_db, close_db, SessionLocal
from database.models import (
    User,
    GraphNode,
    GraphEdge,
    Memory,
    Workflow,
)


class GraphStates(StatesGroup):
    waiting_node_name = State()
    waiting_connection = State()
    waiting_delete_id = State()


class MemoryStates(StatesGroup):
    waiting_save = State()
    waiting_search = State()
    waiting_delete = State()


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

        user.username = telegram_user.username
        user.first_name = telegram_user.first_name

        if user.language_source == "auto":
            user.language_code = detected
            await session.commit()
            return detected

        await session.commit()
        return normalize_language(user.language_code)


async def save_user_language(telegram_user, language):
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
                language_code=language,
                language_source="manual",
            )
            session.add(user)
        else:
            user.language_code = language
            user.language_source = "manual"

        await session.commit()


def main_menu(language):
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


def language_menu(current_language):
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


def submenu(module, language):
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


async def show_graph_nodes(message, telegram_user):
    user_id = await get_internal_user_id(telegram_user)

    async with SessionLocal() as session:
        result = await session.scalars(
            select(GraphNode)
            .where(GraphNode.user_id == user_id)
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


async def show_memories(message, telegram_user):
    user_id = await get_internal_user_id(telegram_user)

    async with SessionLocal() as session:
        result = await session.scalars(
            select(Memory)
            .where(Memory.user_id == user_id)
            .order_by(Memory.id.desc())
            .limit(30)
        )
        memories = result.all()

    if not memories:
        await message.answer("You have no saved memories.")
        return

    lines = ["<b>YOUR MEMORIES</b>"]

    for memory in memories:
        lines.append(
            f"\n<b>ID:</b> {memory.id}\n"
            f"<b>Title:</b> {memory.title}\n"
            f"<b>Content:</b> {memory.content[:250]}"
        )

    await message.answer("\n".join(lines))


async def process_graph_input(message, state):
    current_state = await state.get_state()

    if not message.text:
        await message.answer("Please send text.")
        return

    value = message.text.strip()
    user_id = await get_internal_user_id(message.from_user)

    if current_state == GraphStates.waiting_node_name.state:
        if not value or len(value) > 150:
            await message.answer(
                "Node name must be 1 to 150 characters."
            )
            return

        async with SessionLocal() as session:
            existing = await session.scalar(
                select(GraphNode).where(
                    GraphNode.user_id == user_id,
                    GraphNode.name == value,
                )
            )

            if existing:
                await message.answer("This node already exists.")
                await state.clear()
                return

            node = GraphNode(
                user_id=user_id,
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
            await message.answer(
                "Send two numeric node IDs separated by a space."
            )
            return

        source_id, target_id = map(int, parts)

        if source_id == target_id:
            await message.answer("A node cannot connect to itself.")
            return

        async with SessionLocal() as session:
            result = await session.scalars(
                select(GraphNode).where(
                    GraphNode.user_id == user_id,
                    GraphNode.id.in_([source_id, target_id]),
                )
            )

            if len(result.all()) != 2:
                await message.answer(
                    "One or both nodes were not found."
                )
                return

            session.add(
                GraphEdge(
                    user_id=user_id,
                    source_id=source_id,
                    target_id=target_id,
                    relation="related",
                )
            )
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
                    GraphNode.user_id == user_id,
                )
            )

            if node is None:
                await message.answer("Node not found.")
                return

            await session.execute(
                delete(GraphEdge).where(
                    GraphEdge.user_id == user_id,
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


async def process_memory_input(message, state):
    current_state = await state.get_state()

    if not message.text:
        await message.answer("Please send text.")
        return

    value = message.text.strip()
    user_id = await get_internal_user_id(message.from_user)

    if current_state == MemoryStates.waiting_save.state:
        if "|" not in value:
            await message.answer("Format: Title | Content")
            return

        title, content = value.split("|", 1)
        title = title.strip()
        content = content.strip()

        if not title or not content:
            await message.answer(
                "Title and content cannot be empty."
            )
            return

        if len(title) > 200:
            await message.answer("Title is too long.")
            return

        async with SessionLocal() as session:
            memory = Memory(
                user_id=user_id,
                title=title,
                content=content,
                category="general",
                tags=[],
            )

            session.add(memory)
            await session.commit()
            await session.refresh(memory)
            memory_id = memory.id

        await state.clear()
        await message.answer(
            f"Memory saved successfully.\nID: {memory_id}"
        )
        return

    if current_state == MemoryStates.waiting_search.state:
        async with SessionLocal() as session:
            result = await session.scalars(
                select(Memory).where(
                    Memory.user_id == user_id,
                    (
                        Memory.title.ilike(f"%{value}%")
                        | Memory.content.ilike(f"%{value}%")
                    ),
                ).order_by(Memory.id.desc()).limit(20)
            )
            memories = result.all()

        if not memories:
            await message.answer("No matching memories found.")
        else:
            lines = ["<b>SEARCH RESULTS</b>"]

            for memory in memories:
                lines.append(
                    f"\nID: {memory.id}\n"
                    f"Title: {memory.title}\n"
                    f"Content: {memory.content[:250]}"
                )

            await message.answer("\n".join(lines))

        await state.clear()
        return

    if current_state == MemoryStates.waiting_delete.state:
        if not value.isdigit():
            await message.answer("Send a numeric memory ID.")
            return

        async with SessionLocal() as session:
            result = await session.execute(
                delete(Memory).where(
                    Memory.id == int(value),
                    Memory.user_id == user_id,
                )
            )
            await session.commit()
            deleted = result.rowcount

        await state.clear()

        if deleted:
            await message.answer("Memory deleted successfully.")
        else:
            await message.answer("Memory not found.")


async def graph_input_handler(message, state):
    await process_graph_input(message, state)


async def memory_input_handler(message, state):
    await process_memory_input(message, state)


# ---------------- FLOW COMMANDS ----------------

@dp.message(Command("workflow_create"))
async def workflow_create_handler(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].strip():
        await message.answer("Usage: /workflow_create Workflow Name")
        return

    name = parts[1].strip()

    if len(name) > 150:
        await message.answer("Workflow name is too long.")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = Workflow(
            user_id=user_id,
            name=name,
            definition={"steps": []},
            enabled=False,
        )
        session.add(workflow)
        await session.commit()
        await session.refresh(workflow)
        workflow_id = workflow.id

    await message.answer(
        f"Workflow created successfully.\n"
        f"ID: {workflow_id}\n"
        f"Name: {name}\n"
        f"Status: Disabled"
    )


@dp.message(Command("workflows"))
async def workflows_handler(message: Message):
    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.scalars(
            select(Workflow)
            .where(Workflow.user_id == user_id)
            .order_by(Workflow.id.desc())
            .limit(50)
        )
        workflows = result.all()

    if not workflows:
        await message.answer("No workflows found.")
        return

    lines = ["<b>YOUR WORKFLOWS</b>"]

    for workflow in workflows:
        status = "Enabled" if workflow.enabled else "Disabled"
        lines.append(
            f"\nID: {workflow.id}\n"
            f"Name: {workflow.name}\n"
            f"Status: {status}"
        )

    await message.answer("\n".join(lines))


@dp.message(Command("workflow_delete"))
async def workflow_delete_handler(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_delete ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        result = await session.execute(
            delete(Workflow).where(
                Workflow.id == int(parts[1]),
                Workflow.user_id == user_id,
            )
        )
        await session.commit()
        deleted = result.rowcount

    if deleted:
        await message.answer("Workflow deleted successfully.")
    else:
        await message.answer("Workflow not found.")


@dp.message(Command("workflow_enable"))
async def workflow_enable_handler(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_enable ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == int(parts[1]),
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        workflow.enabled = True
        await session.commit()

    await message.answer("Workflow enabled successfully.")


@dp.message(Command("workflow_disable"))
async def workflow_disable_handler(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_disable ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == int(parts[1]),
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        workflow.enabled = False
        await session.commit()

    await message.answer("Workflow disabled successfully.")


@dp.message(Command("workflow_run"))
async def workflow_run_handler(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /workflow_run ID")
        return

    user_id = await get_internal_user_id(message.from_user)

    async with SessionLocal() as session:
        workflow = await session.scalar(
            select(Workflow).where(
                Workflow.id == int(parts[1]),
                Workflow.user_id == user_id,
            )
        )

        if workflow is None:
            await message.answer("Workflow not found.")
            return

        if not workflow.enabled:
            await message.answer(
                "Workflow is disabled. Enable it first."
            )
            return

        definition = workflow.definition

    try:
        completed = await execute_workflow(
            bot=bot,
            chat_id=message.chat.id,
            definition=definition,
        )

        await message.answer(
            f"Workflow completed successfully.\n"
            f"Steps executed: {completed}"
        )

    except WorkflowExecutionError as error:
        await message.answer(f"Workflow error: {error}")

    except Exception:
        await message.answer(
            "Workflow execution failed. Check Railway logs."
        )


async def main():
    setup_logger()

    db_initialized = False
    redis_initialized = False
    scheduler_started = False

    try:
        await init_db()
        db_initialized = True

        await init_redis()
        redis_initialized = True

        # Install activity logging at Dispatcher level.
        # This covers root handlers and included routers.
        activity_middleware = ActivityLoggingMiddleware()
        dp.message.outer_middleware(activity_middleware)
        dp.callback_query.outer_middleware(activity_middleware)

        dp.include_router(router)

        await start_scheduler(bot)
        scheduler_started = True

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
                await callback.answer(
                    "Invalid language.",
                    show_alert=True,
                )
                return

            await save_user_language(callback.from_user, language)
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
                f"<b>{t(language, 'status')}</b>\n\n"
                f"SHION CORE: ONLINE",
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
                await callback.answer(
                    "Unknown module.",
                    show_alert=True,
                )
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
                await state.set_state(
                    GraphStates.waiting_node_name
                )
                await callback.message.answer(
                    t(language, "prompt_node")
                )

            elif action == "connect_nodes":
                await state.set_state(
                    GraphStates.waiting_connection
                )
                await callback.message.answer(
                    t(language, "prompt_connect")
                )

            elif action == "show_graph":
                await show_graph_nodes(
                    callback.message,
                    callback.from_user,
                )

            elif action == "delete_node":
                await state.set_state(
                    GraphStates.waiting_delete_id
                )
                await callback.message.answer(
                    t(language, "prompt_node_delete")
                )

            elif action == "save_memory":
                await state.set_state(
                    MemoryStates.waiting_save
                )
                await callback.message.answer(
                    t(language, "prompt_save")
                )

            elif action == "show_memories":
                await show_memories(
                    callback.message,
                    callback.from_user,
                )

            elif action == "search_memory":
                await state.set_state(
                    MemoryStates.waiting_search
                )
                await callback.message.answer(
                    t(language, "prompt_memory_search")
                )

            elif action == "delete_memory":
                await state.set_state(
                    MemoryStates.waiting_delete
                )
                await callback.message.answer(
                    t(language, "prompt_memory_delete")
                )

            else:
                prompt_key = PROMPTS.get(action)

                if prompt_key:
                    await callback.message.answer(
                        t(language, prompt_key)
                    )
                elif action == "download_help":
                    await callback.message.answer(
                        t(language, "download_help")
                    )
                else:
                    await callback.message.answer(
                        "This action is not connected yet."
                    )

            await callback.answer()

        dp.message.register(
            graph_input_handler,
            GraphStates.waiting_node_name,
        )
        dp.message.register(
            graph_input_handler,
            GraphStates.waiting_connection,
        )
        dp.message.register(
            graph_input_handler,
            GraphStates.waiting_delete_id,
        )

        dp.message.register(
            memory_input_handler,
            MemoryStates.waiting_save,
        )
        dp.message.register(
            memory_input_handler,
            MemoryStates.waiting_search,
        )
        dp.message.register(
            memory_input_handler,
            MemoryStates.waiting_delete,
        )

        await dp.start_polling(bot)

    finally:
        if scheduler_started:
            await stop_scheduler()

        await stop_all_tasks()

        if redis_initialized:
            await close_redis()

        if db_initialized:
            await close_db()

        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
