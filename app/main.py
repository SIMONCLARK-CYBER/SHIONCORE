
import asyncio

from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from app.bot import bot, dp
from app.config import settings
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


start_router = Router()


MODULE_ACTIONS = {
    "graph": [
        "create_node",
        "connect_nodes",
        "show_graph",
        "delete_node",
    ],
    "download": [
        "download_help",
    ],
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
    "agents": [
        "list_agents",
    ],
}


PROMPTS = {
    "create_node": "prompt_node",
    "connect_nodes": "prompt_connect",
    "delete_node": "prompt_node_delete",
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
            User.__table__.select().where(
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
            User.__table__.select().where(
                User.telegram_id == telegram_id
            )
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
    modules = [
        "graph",
        "download",
        "memory",
        "flow",
        "vault",
        "radar",
        "lab",
        "agents",
    ]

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
    actions = MODULE_ACTIONS.get(module, [])
    keyboard = []

    for action in actions:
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


@start_router.message(CommandStart())
async def start_handler(message: Message):
    language = await get_user_language(message.from_user)

    await message.answer(
        f"<b>SHION CORE</b>\n\n"
        f"{t(language, 'welcome')}\n\n"
        f"{t(language, 'select_module')}",
        reply_markup=main_menu(language),
    )


@start_router.callback_query(F.data == "menu:settings")
async def settings_handler(callback: CallbackQuery):
    language = await get_user_language(callback.from_user)

    await callback.message.edit_text(
        t(language, "choose_language"),
        reply_markup=language_menu(language),
    )

    await callback.answer()


@start_router.callback_query(F.data.startswith("lang:"))
async def language_handler(callback: CallbackQuery):
    language = callback.data.split(":", 1)[1]

    if language not in SUPPORTED_LANGUAGES:
        await callback.answer(
            "Invalid language selection.",
            show_alert=True,
        )
        return

    await save_user_language(callback.from_user.id, language)

    await callback.message.edit_text(
        f"{t(language, 'language_changed')}\n\n"
        f"{t(language, 'select_module')}",
        reply_markup=main_menu(language),
    )

    await callback.answer()


@start_router.callback_query(F.data == "menu:home")
async def home_handler(callback: CallbackQuery):
    language = await get_user_language(callback.from_user)

    await callback.message.edit_text(
        f"<b>SHION CORE</b>\n\n"
        f"{t(language, 'welcome')}\n\n"
        f"{t(language, 'select_module')}",
        reply_markup=main_menu(language),
    )

    await callback.answer()


@start_router.callback_query(F.data == "menu:status")
async def status_handler(callback: CallbackQuery):
    language = await get_user_language(callback.from_user)

    await callback.message.edit_text(
        f"<b>{t(language, 'status')}</b>\n\n"
        f"SHION CORE: ONLINE",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=t(language, "back"),
                        callback_data="menu:home",
                    )
                ]
            ]
        ),
    )

    await callback.answer()


@start_router.callback_query(F.data.startswith("menu:"))
async def module_handler(callback: CallbackQuery):
    language = await get_user_language(callback.from_user)
    module = callback.data.split(":", 1)[1]

    if module not in MODULE_ACTIONS:
        await callback.answer("Unknown module", show_alert=True)
        return

    await callback.message.edit_text(
        f"<b>{t(language, module)}</b>\n\n"
        f"{t(language, 'select_action')}",
        reply_markup=submenu(module, language),
    )

    await callback.answer()


@start_router.callback_query(F.data.startswith("cmd:"))
async def command_handler(callback: CallbackQuery):
    language = await get_user_language(callback.from_user)
    action = callback.data.split(":", 1)[1]

    prompt_key = PROMPTS.get(action)

    if prompt_key:
        response = t(language, prompt_key)
    else:
        response = t(language, "download_help")

    await callback.message.answer(response)
    await callback.answer()


async def main():
    setup_logger()

    await init_db()
    await init_redis()

    dp.include_router(start_router)
    dp.include_router(router)

    try:
        await dp.start_polling(bot)
    finally:
        await close_redis()
        await close_db()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
