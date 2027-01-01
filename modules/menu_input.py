
"""پردازش دکمه‌های Flow، Vault، Radar، Lab و Download."""
import hashlib
import json
import logging

from aiogram import Dispatcher, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy import delete, select

from core.i18n import normalize_language
from core.security import decrypt_text, encrypt_text
from core.users import get_internal_user_id
from database.database import SessionLocal
from database.models import LabRecord, RadarAlert, User, VaultItem, Workflow


logger = logging.getLogger("SHION_CORE.menu_inputs")


class MenuInput(StatesGroup):
    create_workflow = State()
    delete_workflow = State()
    save_item = State()
    read_item = State()
    delete_item = State()
    add_alert = State()
    generate_hash = State()
    analyze_text = State()


PROMPTS = {
    "create_workflow": ("نام Workflow را بفرست.", "Send the workflow name."),
    "delete_workflow": ("شماره (ID) Workflow را برای حذف بفرست.", "Send the workflow ID to delete."),
    "save_item": ("این‌طور بفرست:\nعنوان | متن خصوصی", "Send:\nTitle | private text"),
    "read_item": ("شماره (ID) مورد را بفرست.", "Send the item ID."),
    "delete_item": ("شماره (ID) مورد را برای حذف بفرست.", "Send the item ID to delete."),
    "add_alert": ("عنوان هشدار را بفرست.", "Send the alert title."),
    "generate_hash": ("متن را برای ساخت هش بفرست.", "Send the text to hash."),
    "analyze_text": ("متن را برای تحلیل بفرست.", "Send the text to analyze."),
}

INSTANT_ACTIONS = {
    "show_workflows",
    "list_items",
    "radar_status",
    "show_alerts",
    "download_help",
}

VAULT_ACTIONS = {"save_item", "list_items", "read_item", "delete_item"}

ACTIONS = {f"cmd:{name}" for name in (*PROMPTS, *INSTANT_ACTIONS)}


async def get_language(telegram_user) -> str:
    async with SessionLocal() as session:
        saved = await session.scalar(
            select(User.language_code).where(
                User.telegram_id == telegram_user.id
            )
        )

    return normalize_language(saved or telegram_user.language_code)


def say(language: str, fa: str, en: str) -> str:
    return fa if language == "fa" else en


async def reply(message: Message, text: str, **kwargs):
    # parse_mode=None: متن کاربر به‌عنوان HTML تفسیر نشود
    await message.answer(text, parse_mode=None, **kwargs)


def parse_id(value: str):
    if not value.isdecimal():
        return None

    number = int(value)
    return number if 0 < number < 2**31 else None


async def latest(model, user_id: int):
    async with SessionLocal() as session:
        result = await session.scalars(
            select(model)
            .where(model.user_id == user_id)
            .order_by(model.id.desc())
            .limit(30)
        )
        return result.all()


async def add_row(row) -> int:
    async with SessionLocal() as session:
        session.add(row)
        await session.commit()
        await session.refresh(row)
        return row.id


async def delete_row(model, row_id: int, user_id: int) -> bool:
    async with SessionLocal() as session:
        result = await session.execute(
            delete(model).where(
                model.id == row_id,
                model.user_id == user_id,
            )
        )
        await session.commit()
        return bool(result.rowcount)


async def on_button(callback: CallbackQuery, state: FSMContext):
    action = callback.data.split(":", 1)[1]
    message = callback.message
    language = await get_language(callback.from_user)

    await state.clear()

    if action in VAULT_ACTIONS and message.chat.type != "private":
        await callback.answer(
            say(language, "Vault فقط در چت خصوصی.", "Vault works in private chat only."),
            show_alert=True,
        )
        return

    await callback.answer()

    if action in PROMPTS:
        await state.set_state(getattr(MenuInput, action))
        cancel = InlineKeyboardMarkup(
            inline_keyboard=[[
                InlineKeyboardButton(
                    text=say(language, "لغو", "Cancel"),
                    callback_data="menu:home",
                )
            ]]
        )
        await reply(message, say(language, *PROMPTS[action]), reply_markup=cancel)
        return

    if action == "download_help":
        await reply(message, "/download https://example.com/audio.mp3")
        return

    if action == "radar_status":
        await reply(
            message,
            say(
                language,
                "Radar روشن است.\nموتور هشدار هنوز ساخته نشده.",
                "Radar is online.\nThe alert engine is not built yet.",
            ),
        )
        return

    user_id = await get_internal_user_id(callback.from_user)
    model, field = {
        "show_workflows": (Workflow, "name"),
        "list_items": (VaultItem, "label"),
        "show_alerts": (RadarAlert, "title"),
    }[action]

    rows = await latest(model, user_id)

    if not rows:
        await reply(message, say(language, "موردی نیست.", "Nothing saved yet."))
        return

    await reply(
        message,
        "\n".join(f"#{row.id} | {getattr(row, field)[:100]}" for row in rows),
    )


async def handle_value(action: str, value: str, message: Message, language: str) -> bool:
    """True یعنی ورودی پذیرفته شد و حالت انتظار تمام است."""
    user_id = await get_internal_user_id(message.from_user)

    if action == "create_workflow":
        if len(value) > 150:
            await reply(message, say(language, "نام خیلی بلند است.", "Name is too long."))
            return False

        new_id = await add_row(Workflow(
            user_id=user_id,
            name=value,
            definition={"steps": []},
            enabled=False,
        ))
        await reply(
            message,
            say(language, "ساخته شد.", "Created.")
            + f" ID: {new_id}\n/workflow_add_message {new_id} "
            + say(language, "متن پیام", "Your message"),
        )

    elif action in {"delete_workflow", "delete_item"}:
        row_id = parse_id(value)

        if row_id is None:
            await reply(message, say(language, "فقط عدد بفرست.", "Send a number."))
            return False

        model = Workflow if action == "delete_workflow" else VaultItem
        done = await delete_row(model, row_id, user_id)
        await reply(
            message,
            say(language, "حذف شد.", "Deleted.") if done
            else say(language, "پیدا نشد.", "Not found."),
        )

    elif action == "save_item":
        label, separator, content = value.partition("|")
        label, content = label.strip(), content.strip()

        if not separator or not label or not content or len(content) > 3500:
            await reply(message, say(language, *PROMPTS["save_item"]))
            return False

        try:
            encrypted = encrypt_text(content)
        except RuntimeError:
            await reply(
                message,
                say(
                    language,
                    "Vault تنظیم نشده: ENCRYPTION_KEY درست نیست.",
                    "Vault is not configured: check ENCRYPTION_KEY.",
                ),
            )
            return True

        new_id = await add_row(VaultItem(
            user_id=user_id,
            label=label[:150],
            encrypted_content=encrypted,
        ))

        try:
            await message.delete()
        except Exception:
            logger.warning("Could not delete the vault input message")

        await reply(
            message,
            say(language, "رمزنگاری و ذخیره شد.", "Encrypted and saved.")
            + f" ID: {new_id}",
        )

    elif action == "read_item":
        row_id = parse_id(value)

        if row_id is None:
            await reply(message, say(language, "فقط عدد بفرست.", "Send a number."))
            return False

        async with SessionLocal() as session:
            item = await session.scalar(
                select(VaultItem).where(
                    VaultItem.id == row_id,
                    VaultItem.user_id == user_id,
                )
            )

        if item is None:
            await reply(message, say(language, "پیدا نشد.", "Not found."))
            return True

        try:
            content = decrypt_text(item.encrypted_content)
        except (RuntimeError, ValueError):
            await reply(message, say(language, "رمزگشایی نشد.", "Unable to decrypt."))
            return True

        await reply(message, f"{item.label}\n\n{content}"[:4000], protect_content=True)

    elif action == "add_alert":
        if len(value) > 150:
            await reply(message, say(language, "عنوان خیلی بلند است.", "Title is too long."))
            return False

        await add_row(RadarAlert(
            user_id=user_id,
            title=value,
            condition={"type": "manual"},
            enabled=True,
        ))
        await reply(message, say(language, "هشدار ذخیره شد.", "Alert saved."))

    else:
        if action == "generate_hash":
            operation = "sha256"
            result = hashlib.sha256(value.encode("utf-8")).hexdigest()
        else:
            operation = "text_analysis"
            words = value.split()
            result = json.dumps(
                {
                    "characters": len(value),
                    "words": len(words),
                    "lines": len(value.splitlines()),
                    "unique_words": len(set(words)),
                },
                indent=2,
            )

        await add_row(LabRecord(
            user_id=user_id,
            operation=operation,
            input_data=value,
            result=result,
        ))
        await reply(message, result)

    return True


async def on_input(message: Message, state: FSMContext):
    language = await get_language(message.from_user)
    value = (message.text or "").strip()

    if not value:
        await reply(message, say(language, "متن بفرست.", "Please send text."))
        return

    action = (await state.get_state()).split(":", 1)[1]

    try:
        finished = await handle_value(action, value, message, language)
    except Exception:
        logger.exception("Menu input failed: action=%s", action)
        await reply(message, say(language, "خطا رخ داد.", "Something went wrong."))
        finished = True

    if finished:
        await state.clear()


async def cancel_on_navigation(handler, event, data):
    """دستور جدید یا دکمه‌ی منو، انتظار قبلی را لغو می‌کند."""
    raw_state = data.get("raw_state") or ""

    if raw_state.startswith("MenuInput:"):
        if isinstance(event, CallbackQuery):
            leaving = (event.data or "").startswith(("menu:", "cmd:", "lang:"))
        else:
            leaving = (event.text or "").startswith("/")

        if leaving:
            await data["state"].clear()
            data["raw_state"] = None

    return await handler(event, data)


def register_menu_inputs(dp: Dispatcher):
    dp.message.outer_middleware(cancel_on_navigation)
    dp.callback_query.outer_middleware(cancel_on_navigation)

    dp.callback_query.register(on_button, F.data.in_(ACTIONS))
    dp.message.register(
        on_input,
        StateFilter(MenuInput),
        ~F.text.startswith("/"),
    )
