import logging
import re
import time
from pathlib import Path

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile

from modules.reaction_settings import reactions_enabled

router = Router(name="smart_reactions")
logger = logging.getLogger("SHION_CORE.smart_reactions")

ROOT = Path(__file__).resolve().parent.parent
REACTION_COOLDOWN = 5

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

            if not phrase:
                continue

            pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"

            if re.search(pattern, normalized):
                matches.append((len(phrase), filename))

    if not matches:
        return None

    matches.sort(reverse=True)
    return matches[0][1]


async def send_shion_sticker(message: Message, filename: str):
    path = find_sticker(filename)

    if not path:
        logger.error("SHION sticker not found: %s", filename)
        return False

    try:
        await message.answer_sticker(FSInputFile(path))
        return True

    except Exception:
        logger.exception("SHION sticker sending failed")
        return False


@router.message(Command("shion_reaction_test"))
async def shion_reaction_test(message: Message):
    success = await send_shion_sticker(
        message,
        "07_love_heart.webp"
    )

    if success:
        await message.answer("SHION sticker test: SUCCESS ❤️")
    else:
        await message.answer(
            "SHION sticker test: FAILED. Check Railway Deploy Logs."
        )


@router.message(F.text & ~F.text.startswith("/"))
async def smart_reaction_handler(message: Message):
    if not message.from_user or message.from_user.is_bot:
        return

    if not reactions_enabled():
        return

    filename = detect_sticker(message.text or "")

    if not filename:
        return

    key = (message.chat.id, message.from_user.id)
    now = time.monotonic()
    previous = _last_reaction.get(key, 0)

    if now - previous < REACTION_COOLDOWN:
        return

    success = await send_shion_sticker(message, filename)

    if success:
        _last_reaction[key] = now