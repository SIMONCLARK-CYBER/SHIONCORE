import logging
import re
import time
import unicodedata
from pathlib import Path

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal

router = Router(name="smart_reactions")
logger = logging.getLogger("SHION_CORE.smart_reactions")

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets" / "shion_reactions"

_enabled = True
_last_reaction = {}
COOLDOWN_SECONDS = 2

REACTIONS = {
    "01": ("تأیید", "01_approve_thumbs_up.webp",
           ["عالیه", "آفرین", "درسته", "تایید", "تأیید", "اوکی", "باشه", "قبوله", "موافقم", "خوبه"]),
    "02": ("احترام", "02_respect_prayer_hands.webp",
           ["احترام", "لطف کردی", "سپاس", "تشکر", "مرسی", "مچکرم"]),
    "03": ("سؤال", "03_question_confused.webp",
           ["چرا", "چطور", "چی شد", "یعنی چی", "منظورت", "متوجه نشدم", "سوال", "سؤال", "؟"]),
    "04": ("خفن", "04_cool_sunglasses.webp",
           ["خفن", "باحال", "ترکوندی", "کول", "cool", "nice"]),
    "05": ("عصبانیت", "05_angry.webp",
           ["عصبانی", "اعصابم", "حرص", "افتضاح", "مزخرف", "ناراحتم"]),
    "06": ("لوگوی SHION", None,
           ["شین", "shion", "شاین کور", "shion core"]),
    "07": ("قلب", "07_love_heart.webp",
           ["عاشقتم", "دوستت دارم", "قلب", "عشقی", "❤️", "💙", "💜", "🖤", "💕", "😍"]),
    "08": ("مرموز", None,
           ["مرموز", "راز", "مخفی", "ناپیدا", "mysterious", "secret"]),
    "09": ("تاج", None,
           ["پادشاه", "سلطان", "رئیس", "boss", "king", "legend", "افسانه"]),
    "10": ("نوشته SHION", None,
           ["لوگو", "برند", "اسم شین", "نام شین", "wordmark"]),
    "11": ("جهان", "11_world_globe.webp",
           ["دنیا", "جهان", "جهانی", "world", "earth", "زمین"]),
    "12": ("سکوت", "12_shush.webp",
           ["ساکت", "هیس", "سکوت", "راز بمونه", "بین خودمون", "shhh"]),
    "13": ("توقف", "13_stop_no.webp",
           ["نه", "نخیر", "نکن", "توقف", "بس کن", "مخالفم", "stop", "no"]),
    "14": ("کار", "14_laptop_work.webp",
           ["کار", "برنامه نویسی", "برنامه‌نویسی", "کدنویسی", "سیستم", "پروژه", "coding", "work"]),
    "15": ("ماه قرمز", "15_red_moon_night.webp",
           ["شب", "ماه", "نیمه شب", "نیمه‌شب", "تاریکی", "شب بخیر", "good night"]),
    "16": ("گلیچ", None,
           ["گلیچ", "glitch", "اختلال", "خطای سیستمی", "سیستم خراب"]),
    "17": ("محافظ", None,
           ["محافظ", "نگهبان", "امنیت", "حفاظت", "guardian", "protect"]),
    "18": ("قهوه", "18_shion_coffee.webp",
           ["قهوه", "کافه", "استراحت", "خسته نباشی", "coffee", "کافئین"]),
}


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    value = value.replace("ي", "ی").replace("ك", "ک")
    value = value.replace("\u200c", " ")
    return " ".join(value.lower().split())


def contains_keyword(message_text: str, keyword: str) -> bool:
    """کلمه‌ها فقط به‌صورت کامل، ایموجی و علامت‌ها هر جا."""
    keyword = normalize_text(keyword)

    if not any(char.isalnum() for char in keyword):
        return keyword in message_text

    pattern = rf"(?<!\w){re.escape(keyword)}(?!\w)"
    return re.search(pattern, message_text) is not None


def match_reaction(value: str):
    normalized = normalize_text(value)

    for reaction_id, (_, _, keywords) in REACTIONS.items():
        if any(contains_keyword(normalized, keyword) for keyword in keywords):
            return reaction_id

    return None


def find_sticker(number: str):
    _, filename, _ = REACTIONS[number]

    if filename:
        candidates = [ASSETS_DIR / filename, ROOT / filename]
        for path in candidates:
            if path.is_file():
                return path

    for folder in (ASSETS_DIR, ROOT):
        if folder.is_dir():
            matches = sorted(folder.glob(f"{number}_*.webp"))
            if matches:
                return matches[0]

    return None


async def ensure_settings_table():
    async with SessionLocal() as session:
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS shion_reaction_settings (
                reaction_id VARCHAR(2) PRIMARY KEY,
                enabled BOOLEAN NOT NULL DEFAULT TRUE
            )
        """))
        await session.commit()


async def get_reaction_states():
    await ensure_settings_table()

    async with SessionLocal() as session:
        result = await session.execute(text(
            "SELECT reaction_id, enabled FROM shion_reaction_settings"
        ))
        saved = {row[0]: row[1] for row in result.fetchall()}

    return {
        number: saved.get(number, True)
        for number in REACTIONS
    }


async def set_reaction_state(number: str, enabled: bool):
    await ensure_settings_table()

    async with SessionLocal() as session:
        await session.execute(text("""
            INSERT INTO shion_reaction_settings (reaction_id, enabled)
            VALUES (:reaction_id, :enabled)
            ON CONFLICT (reaction_id)
            DO UPDATE SET enabled = EXCLUDED.enabled
        """), {
            "reaction_id": number,
            "enabled": enabled,
        })
        await session.commit()


async def set_all_reactions(enabled: bool):
    await ensure_settings_table()

    async with SessionLocal() as session:
        for number in REACTIONS:
            await session.execute(text("""
                INSERT INTO shion_reaction_settings (reaction_id, enabled)
                VALUES (:reaction_id, :enabled)
                ON CONFLICT (reaction_id)
                DO UPDATE SET enabled = EXCLUDED.enabled
            """), {
                "reaction_id": number,
                "enabled": enabled,
            })
        await session.commit()


def panel_keyboard(states):
    rows = []

    for number, (name, _, _) in REACTIONS.items():
        status = "🟢" if states[number] else "🔴"
        rows.append([
            InlineKeyboardButton(
                text=f"{status} {number} - {name}",
                callback_data=f"shion_rx_toggle:{number}",
            )
        ])

    rows.append([
        InlineKeyboardButton(
            text="🟢 فعال‌سازی همه",
            callback_data="shion_rx_all:on",
        ),
        InlineKeyboardButton(
            text="🔴 خاموش‌کردن همه",
            callback_data="shion_rx_all:off",
        ),
    ])

    return InlineKeyboardMarkup(inline_keyboard=rows)


async def panel_text(states):
    active = sum(1 for value in states.values() if value)
    return (
        "SHION REACTION CONTROL PANEL\n\n"
        f"وضعیت فعال: {active} از ۱۸\n"
        "برای تغییر وضعیت هر واکنش روی دکمه آن بزن."
    )


@router.message(Command("reaction_panel"))
async def reaction_panel(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("دسترسی غیرمجاز.")
        return

    states = await get_reaction_states()
    await message.answer(
        await panel_text(states),
        reply_markup=panel_keyboard(states),
    )


@router.callback_query(F.data.startswith("shion_rx_toggle:"))
async def toggle_reaction(callback: CallbackQuery):
    if not callback.from_user or not is_admin(callback.from_user.id):
        await callback.answer("دسترسی غیرمجاز.", show_alert=True)
        return

    number = callback.data.split(":")[-1]
    if number not in REACTIONS:
        await callback.answer("واکنش نامعتبر است.")
        return

    states = await get_reaction_states()
    new_state = not states[number]

    await set_reaction_state(number, new_state)
    states = await get_reaction_states()

    await callback.message.edit_text(
        await panel_text(states),
        reply_markup=panel_keyboard(states),
    )
    await callback.answer("تنظیم ذخیره شد.")


@router.callback_query(F.data.startswith("shion_rx_all:"))
async def toggle_all_reactions(callback: CallbackQuery):
    if not callback.from_user or not is_admin(callback.from_user.id):
        await callback.answer("دسترسی غیرمجاز.", show_alert=True)
        return

    action = callback.data.split(":")[-1]
    if action not in ("on", "off"):
        await callback.answer("عملیات نامعتبر است.")
        return

    await set_all_reactions(action == "on")
    states = await get_reaction_states()

    await callback.message.edit_text(
        await panel_text(states),
        reply_markup=panel_keyboard(states),
    )
    await callback.answer("همه تنظیمات ذخیره شدند.")


@router.message(Command("reactions_on"))
async def reactions_on(message: Message):
    global _enabled
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("دسترسی غیرمجاز.")
        return
    _enabled = True
    await message.answer("SHION Smart Reactions: ON")


@router.message(Command("reactions_off"))
async def reactions_off(message: Message):
    global _enabled
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("دسترسی غیرمجاز.")
        return
    _enabled = False
    await message.answer("SHION Smart Reactions: OFF")


@router.message(Command("reactions_status"))
async def reactions_status(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("دسترسی غیرمجاز.")
        return
    states = await get_reaction_states()
    active = sum(states.values())
    await message.answer(
        f"Smart Reactions: {'ON' if _enabled else 'OFF'}\n"
        f"Enabled reactions: {active}/18"
    )


@router.message(Command("shion_reaction_test"))
async def reaction_test(message: Message):
    sticker = find_sticker("07")
    if not sticker:
        await message.answer("فایل استیکر شماره 07 پیدا نشد.")
        return
    await message.answer_sticker(FSInputFile(sticker))


@router.message(F.text & ~F.text.startswith("/"))
async def auto_reaction(message: Message):
    if not _enabled or not message.text:
        return

    if message.from_user and message.from_user.is_bot:
        return

    number = match_reaction(message.text)

    if not number:
        return

    states = await get_reaction_states()
    if not states[number]:
        return

    user_id = message.from_user.id if message.from_user else message.chat.id
    now = time.monotonic()

    if now - _last_reaction.get(user_id, 0) < COOLDOWN_SECONDS:
        return

    sticker = find_sticker(number)
    if not sticker:
        logger.warning("SHION reaction asset not found: %s", number)
        return

    try:
        await message.answer_sticker(FSInputFile(sticker))
        _last_reaction[user_id] = now
    except Exception:
        logger.exception("Failed to send SHION reaction %s", number)
