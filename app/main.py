
import asyncio
import logging

from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from app.bot import bot, dp
from core.router import router
from core.logger import setup_logger
from core.redis import init_redis, close_redis
from database.database import init_db, close_db

logger = logging.getLogger("SHION_CORE")
menu_router = Router(name="menu")


def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🕸️ GRAPH", callback_data="menu:graph"),
            InlineKeyboardButton(text="📥 DOWNLOAD", callback_data="menu:download"),
        ],
        [
            InlineKeyboardButton(text="🧠 MEMORY", callback_data="menu:memory"),
            InlineKeyboardButton(text="⚙️ FLOW", callback_data="menu:flow"),
        ],
        [
            InlineKeyboardButton(text="🔐 VAULT", callback_data="menu:vault"),
            InlineKeyboardButton(text="📡 RADAR", callback_data="menu:radar"),
        ],
        [
            InlineKeyboardButton(text="🧪 LAB", callback_data="menu:lab"),
            InlineKeyboardButton(text="🤖 AGENTS", callback_data="menu:agents"),
        ],
        [
            InlineKeyboardButton(text="🖥 SYSTEM STATUS", callback_data="menu:status"),
        ],
    ])


def submenu(module):
    menus = {
        "graph": [
            ("➕ Create Node", "cmd:node"),
            ("🔗 Connect Nodes", "cmd:connect"),
            ("📊 Show Graph", "cmd:graph"),
            ("🗑 Delete Node", "cmd:node_delete"),
        ],
        "download": [
            ("📥 Download Help", "cmd:download"),
        ],
        "memory": [
            ("➕ Save Memory", "cmd:save"),
            ("📚 Show Memories", "cmd:memories"),
            ("🔎 Search Memory", "cmd:memory_search"),
            ("🗑 Delete Memory", "cmd:delete_memory"),
        ],
        "flow": [
            ("➕ Create Workflow", "cmd:create_flow"),
            ("📋 Show Workflows", "cmd:flows"),
            ("🗑 Delete Workflow", "cmd:flow_delete"),
        ],
        "vault": [
            ("🔐 Save Item", "cmd:vault_save"),
            ("📋 List Items", "cmd:vault_list"),
            ("📖 Read Item", "cmd:vault_read"),
            ("🗑 Delete Item", "cmd:vault_delete"),
        ],
        "radar": [
            ("📡 Radar Status", "cmd:radar"),
            ("➕ Add Alert", "cmd:alert_add"),
            ("📋 Show Alerts", "cmd:alerts"),
        ],
        "lab": [
            ("🔐 Generate Hash", "cmd:hash"),
            ("📊 Analyze Text", "cmd:analyze"),
        ],
        "agents": [
            ("🤖 List Agents", "cmd:agents"),
        ],
    }

    buttons = [
        [InlineKeyboardButton(text=label, callback_data=data)]
        for label, data in menus.get(module, [])
    ]

    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Back to Main Menu",
            callback_data="menu:home",
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


@menu_router.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "<b>SHION CORE</b>\n\n"
        "Unified Intelligence Platform\n"
        "Select a module:",
        reply_markup=main_menu(),
    )


@menu_router.callback_query(F.data.startswith("menu:"))
async def open_menu(callback: CallbackQuery):
    module = callback.data.split(":", 1)[1]

    if module == "home":
        await callback.message.edit_text(
            "<b>SHION CORE</b>\n\nSelect a module:",
            reply_markup=main_menu(),
        )
    elif module == "status":
        await callback.message.answer(
            "Use /status to check system connections."
        )
    else:
        await callback.message.edit_text(
            f"<b>{module.upper()} MODULE</b>\n\nSelect an action:",
            reply_markup=submenu(module),
        )

    await callback.answer()


@menu_router.callback_query(F.data.startswith("cmd:"))
async def run_menu_command(callback: CallbackQuery):
    command = callback.data.split(":", 1)[1]

    prompts = {
        "node": "Send the node name:\nExample: SHION",
        "connect": "Send two node names:\nExample: SHION GRAPH",
        "node_delete": "Send the node ID to delete:",
        "save": "Send title and content:\nExample: project | My note",
        "memory_search": "Send a keyword to search:",
        "delete_memory": "Send the memory ID to delete:",
        "create_flow": "Send the workflow name:",
        "flow_delete": "Send the workflow ID:",
        "vault_save": "Send label and text:\nExample: note Private text",
        "vault_read": "Send the vault item ID:",
        "vault_delete": "Send the vault item ID:",
        "alert_add": "Send the alert title:",
        "hash": "Send the text to hash:",
        "analyze": "Send the text to analyze:",
    }

    if command in prompts:
        await callback.message.answer(prompts[command])
    else:
        await callback.message.answer(
            f"Send this command:\n/{command}"
        )

    await callback.answer()


async def main():
    setup_logger()

    try:
        await init_db()
        logger.info("PostgreSQL connected")

        await init_redis()
        logger.info("Redis connected")

        dp.include_router(menu_router)
        dp.include_router(router)

        logger.info("SHION CORE started")
        await dp.start_polling(bot)

    except Exception:
        logger.exception("Application startup failed")
        raise

    finally:
        await close_redis()
        await close_db()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
