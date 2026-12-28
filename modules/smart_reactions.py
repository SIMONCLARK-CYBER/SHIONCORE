import logging
import re
import time
from pathlib import Path

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile

router = Router(name="smart_reactions")
logger = logging.getLogger("SHION_CORE.smart_reactions")

ROOT = Path(__file__).resolve().parent.parent
REACTION_COOLDOWN = 5

_enabled = True
_last_reaction = {}

REACTIONS = {
    "01_approve_thumbs_up.webp": (
        "اوکی", "باشه", "قبوله", "تایید", "تأیید",
        "درسته", "آفرین", "okay", "ok", "agreed"
    ),
    "02_respect_prayer_hands.webp": (
        "ممنون", "مرسی", "متشکرم", "سپاس",
        "تشکر", "thanks", "thank you", "thx"
    ),
    "03_question_confused.webp": (
        "چی", "چرا", "چطور", "چجوری",
        "منظورت چیه", "یعنی چی", "what", "why", "how"
    ),
    "04_cool_sunglasses.webp": (
        "خفن", "باحال", "ترکوندی", "فوق العاده",
        "بی نظیر", "awesome", "cool", "legend"
    ),
    "05_angry.webp": (
        "عصبانی", "ناراحتم", "افتضاح",
        "بد شد", "اعصابم خورد"
    ),
    "07_love_heart.webp": (
        "دوستت دارم", "عاشقتم", "قربونت",
        "love you", "love it"
    ),
    "11_world_globe.webp": (
        "اخبار", "خبر", "دنیا", "جهان",
        "اطلاعات", "آپدیت", "news", "update"
    ),
    "12_shush.webp": (
        "راز", "محرمانه", "بین خودمون",
        "به کسی نگو", "سکوت", "secret", "shh"
    ),
    "13_stop_no.webp": (
        "نه", "نخیر", "مخالفم", "قبول ندارم",
        "نمیخوام", "نمی‌خوام", "no", "nope"
    ),
    "14_laptop_work.webp": (
        "کدنویسی", "برنامه نویسی", "برنامه‌نویسی",
        "پروژه", "مشغول کارم", "coding", "programming"
    ),
    "15_red_moon_night.webp": (
        "شب بخیر", "شب‌بخیر", "شبت بخیر",
        "خوابای خوب", "good night"
    ),
    "18_shion_coffee.webp": (
        "قهوه", "کافه", "استراحت",
        "خسته نباشی", "coffee", "break"
    ),
}


def normalize_text(value: str) -> str:
    value = value.lower()
    value = value.replace("ي", "ی").replace("ك", "ک")
    value = value.replace("\u200c", " ")
    return " ".join(value.split()).strip()


def find_sticker(filename: str):
    locations = (
        ROOT / "assets" / "shion_reactions" / filename,
        ROOT / filename,
    )

    for path in locations:
        if path.is_file():
            return path

    return None


def detect_sticker(text: str):
    normalized = normalize_text(text)
    matches = []

    for filename, phrases in REACTIONS.items():
        for phrase in phrases:
            phrase = normalize_text(phrase)

            if phrase and re.search(
                r"(?<!\w)" + re.escape(phrase) + r"(?!\w)",
                normalized
            ):
                matches.append((len(phrase), filename))

    if not matches:
        return None

    return max(matches)[1]


async def send_shion_sticker(message: Message, filename: str):
    path = find_sticker(filename)

    if not path:
        logger.error("Sticker not found: %s", filename)
        return False

    try:
        await message.answer_sticker(FSInputFile(path))
        return True
    except Exception:
        logger.exception("Sticker sending failed")
        return False


@router.message(Command("reactions_on"))
async def reactions_on(message: Message):
    global _enabled
    _enabled = True
    await message.answer("SHION REACTIONS: ON ✅")


@router.message(Command("reactions_off"))
async def reactions_off(message: Message):
    global _enabled
    _enabled = False
    await message.answer("SHION REACTIONS: OFF 🔕")


@router.message(Command("reactions_status"))
async def reactions_status(message: Message):
    status = "ON ✅" if _enabled else "OFF 🔕"
    await message.answer(f"SHION REACTIONS: {status}")


@router.message(Command("shion_reaction_test"))
async def shion_reaction_test(message: Message):
    success = await send_shion_sticker(
        message,
        "07_love_heart.webp"
    )

    await message.answer(
        "SHION sticker test: SUCCESS ❤️"
        if success
        else "SHION sticker test: FAILED"
    )


@router.message(F.text & ~F.text.startswith("/"))
async def smart_reaction_handler(message: Message):
    if not _enabled:
        return

    if not message.from_user or message.from_user.is_bot:
        return

    filename = detect_sticker(message.text or "")

    if not filename:
        return

    key = (message.chat.id, message.from_user.id)
    now = time.monotonic()

    if now - _last_reaction.get(key, 0) < REACTION_COOLDOWN:
        return

    if await send_shion_sticker(message, filename):
        _last_reaction[key] = now