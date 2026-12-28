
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
from sqlalchemy import select

from app.bot import bot, dp
from core.router import router
from core.logger import setup_logger
from core.i18n import (
    normalize_language,
    SUPPORTED_LANGUAGES,
    t,
)
from core.redis import init_redis, close_redis
from database.database import init_db, close_db, SessionLocal
from database.models import User


logger = logging.getLogger("SHION_CORE")
menu_router = Router(name="menu")


async def get_user_language(telegram_user):
    detected_language = normalize_language(
        telegram_user.language_code
    )

    async with SessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(User).where(
                    User.telegram_id == telegram_user.id
                )
            )

            user = result.scalar_one_or_none()

            if user is None:
                user = User(
                    telegram_id=telegram_user.id,
                    username=telegram_user.username,
                    first_name=telegram_user.first_name,
                    language_code=detected_language,
                    language_source="auto",
                )
                session.add(user)

            else:
                user.username = telegram_user.username
                user.first_name = telegram_user.first_name

                if user.language_source == "auto":
                    user.language_code = detected_language

            await session.flush()
            return user.language_code


def main_menu(language):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🕸️ GRAPH",
                callback_data="menu:graph"
            ),
            InlineKeyboardButton(
                text="📥 DOWNLOAD",
                callback_data="menu:download"
            ),
        ],
        [
            InlineKeyboardButton(
                text="🧠 MEMORY",
                callback_data="menu:memory"
            ),
            InlineKeyboardButton(
                text="⚙️ FLOW",
                callback_data="menu:flow"
            ),
        ],
        [
            InlineKeyboardButton(
                text="🔐 VAULT",
                callback_data="menu:vault"
            ),
            InlineKeyboardButton(
                text="📡 RADAR",
                callback_data="menu:radar"
            ),
        ],
        [
            InlineKeyboardButton(
                text="🧪 LAB",
                callback_data="menu:lab"
            ),
            InlineKeyboardButton(
                text="🤖 AGENTS",
                callback_data="menu:agents"
            ),
        ],
        [
            InlineKeyboardButton(
                text=t(language, "status"),
                callback_data="menu:status"
            ),
        ],
        [
            InlineKeyboardButton(
                text=t(language, "settings"),
                callback_data="menu:settings"
            ),
        ],
    ])


def language_menu(current_language):
    buttons = []

    for code, name in SUPPORTED_LANGUAGES.items():
        marker = " ✓" if code == current_language else ""
        buttons.append([
            InlineKeyboardButton(
                text=f"{name}{marker}",
                callback_data=f"lang:{code}"
            )
        ])

    buttons.append([
        InlineKeyboardButton(
            text=t(current_language, "back"),
            callback_data="menu:home"
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def submenu(module, language):
    menus = {
        "graph": [
            ("➕ Create Node", "cmd:node"),
            ("🔗 Connect Nodes", "cmd:connect"),
            ("📊 Show Graph", "cmd:graph"),
            ("🗑 Delete Node", "cmd:node_delete"),
        ],
        "download": [
            ("📥 Download Help", "cmd:download")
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
            ("🤖 List Agents", "cmd:agents")
        ],
    }

    buttons = [
        [
            InlineKeyboardButton(
                text=label,
                callback_data=data
            )
        ]
        for label, data in menus.get(module, [])
    ]

    buttons.append([
        InlineKeyboardButton(
            text=t(language, "back"),
            callback_data="menu:home"
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


@menu_router.message(CommandStart())
async def start(message: Message):
    language = await get_user_language(message.from_user)

    await message.answer(
        "<b>SHION CORE</b>\n\n"
        f"{t(language, 'welcome')}\n\n"
        f"{t(language, 'select_module')}",
        reply_markup=main_menu(language),
    )


@menu_router.callback_query(F.data == "menu:settings")
async def open_settings(callback: CallbackQuery):
    language = await get_user_language(callback.from_user)

    await callback.message.edit_text(
        f"<b>{t(language, 'settings')}</b>\n\n"
        f"{t(language, 'choose_language')}",
        reply_markup=language_menu(language),
    )

    await callback.answer()


@menu_router.callback_query(F.data.startswith("lang:"))
async def change_language(callback: CallbackQuery):
    language = callback.data.split(":", 1)[1]

    if language not in SUPPORTED_LANGUAGES:
        await callback.answer("Invalid language.", show_alert=True)
        return

    async with SessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(User).where(
                    User.telegram_id == callback.from_user.id
                )
            )

            user = result.scalar_one_or_none()

            if user is None:
                user = User(
                    telegram_id=callback.from_user.id,
                    username=callback.from_user.username,
                    first_name=callback.from_user.first_name,
                    language_code=language,
                    language_source="manual",
                )
                session.add(user)
            else:
                user.language_code = language
                user.language_source = "manual"

    await callback.message.edit_text(
        "<b>SHION CORE</b>\n\n"
        f"{t(language, 'language_changed')}\n\n"
        f"{t(language, 'select_module')}",
        reply_markup=main_menu(language),
    )

    await callback.answer()


@menu_router.callback_query(F.data.startswith("menu:"))
async def open_menu(callback: CallbackQuery):
    language = await get_user_language(callback.from_user)
    module = callback.data.split(":", 1)[1]

    if module == "home":
        await callback.message.edit_text(
            "<b>SHION CORE</b>\n\n"
            f"{t(language, 'select_module')}",
            reply_markup=main_menu(language),
        )

    elif module == "status":
        await callback.message.answer(
            f"{t(language, 'status')}\n"
            "Use /status to check connections."
        )

    elif module in {
        "graph", "download", "memory", "flow",
        "vault", "radar", "lab", "agents"
    }:
        await callback.message.edit_text(
            f"<b>{t(language, 'module')} "
            f"{module.upper()}</b>\n\n"
            f"{t(language, 'select_action')}",
            reply_markup=submenu(module, language),
        )

    await callback.answer()


@menu_router.callback_query(F.data.startswith("cmd:"))
async def run_menu_command(callback: CallbackQuery):
    command = callback.data.split(":", 1)[1]

    prompts = {
        "node": "Send the node name:",
        "connect": "Send two node names:",
        "node_delete": "Send the node ID to delete:",
        "save": "Send title and content: title | content",
        "memory_search": "Send a keyword to search:",
        "delete_memory": "Send the memory ID to delete:",
        "create_flow": "Send the workflow name:",
        "flow_delete": "Send the workflow ID:",
        "vault_save": "Send label and text:",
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
