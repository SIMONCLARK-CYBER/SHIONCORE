
import logging
import time
import unicodedata
from pathlib import Path

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile

router = Router(name="smart_reactions")
logger = logging.getLogger("SHION_CORE.smart_reactions")

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets" / "shion_reactions"

_enabled = True
_last_reaction = {}
COOLDOWN_SECONDS = 2

# هر شماره به یکی از ۱۸ تصویر متصل است.
REACTIONS = {
    "01": {
        "file": "01_approve_thumbs_up.webp",
        "keywords": ["عالیه", "آفرین", "درسته", "تایید", "تأیید", "اوکی", "باشه", "قبوله", "موافقم", "خوبه", "دمت گرم", "ممنون"],
    },
    "02": {
        "file": "02_respect_prayer_hands.webp",
        "keywords": ["احترام", "دمت گرم", "لطف کردی", "سپاس", "تشکر", "مرسی", "مچکرم"],
    },
    "03": {
        "file": "03_question_confused.webp",
        "keywords": ["چرا", "چطور", "چی شد", "یعنی چی", "منظورت", "متوجه نشدم", "سوال", "سؤال", "؟"],
    },
    "04": {
        "file": "04_cool_sunglasses.webp",
        "keywords": ["خفن", "باحال", "ترکوندی", "چه باحال", "کول", "cool", "nice"],
    },
    "05": {
        "file": "05_angry.webp",
        "keywords": ["عصبانی", "اعصابم", "حرص", "افتضاح", "مزخرف", "ناراحتم"],
    },
    "06": {
        "file": None,
        "keywords": ["شین", "shion", "شاین کور", "shion core"],
    },
    "07": {
        "file": "07_love_heart.webp",
        "keywords": ["عاشقتم", "دوستت دارم", "قلب", "عشقی", "❤️", "💙", "💜", "🖤", "💕", "😍"],
    },
    "08": {
        "file": None,
        "keywords": ["مرموز", "راز", "مخفی", "ناپیدا", "mysterious", "secret"],
    },
    "09": {
        "file": None,
        "keywords": ["پادشاه", "سلطان", "رئیس", "boss", "king", "legend", "افسانه"],
    },
    "10": {
        "file": None,
        "keywords": ["لوگو", "برند", "اسم شین", "نام شین", "wordmark"],
    },
    "11": {
        "file": "11_world_globe.webp",
        "keywords": ["دنیا", "جهان", "جهانی", "world", "earth", "زمین"],
    },
    "12": {
        "file": "12_shush.webp",
        "keywords": ["ساکت", "هیس", "سکوت", "راز بمونه", "بین خودمون", "shhh"],
    },
    "13": {
        "file": "13_stop_no.webp",
        "keywords": ["نه", "نخیر", "نکن", "توقف", "بس کن", "مخالفم", "stop", "no"],
    },
    "14": {
        "file": "14_laptop_work.webp",
        "keywords": ["کار", "برنامه نویسی", "برنامه‌نویسی", "کدنویسی", "سیستم", "پروژه", "coding", "work"],
    },
    "15": {
        "file": "15_red_moon_night.webp",
        "keywords": ["شب", "ماه", "نیمه شب", "نیمه‌شب", "تاریکی", "شب بخیر", "good night"],
    },
    "16": {
        "file": None,
        "keywords": ["گلیچ", "glitch", "اختلال", "خطای سیستمی", "سیستم خراب"],
    },
    "17": {
        "file": None,
        "keywords": ["محافظ", "نگهبان", "امنیت", "حفاظت", "guardian", "protect"],
    },
    "18": {
        "file": "18_shion_coffee.webp",
        "keywords": ["قهوه", "کافه", "استراحت", "خسته نباشی", "coffee", "کافئین"],
    },
}


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("ي", "ی").replace("ك", "ک")
    text = text.replace("\u200c", " ")
    return " ".join(text.lower().split())


def find_sticker(number: str):
    config = REACTIONS[number]
    filename = config["file"]

    # ابتدا نام دقیق فایل را بررسی می‌کنیم.
    if filename:
        candidates = [
            ASSETS_DIR / filename,
            ROOT / filename,
        ]
        for path in candidates:
            if path.is_file():
                return path

    # اگر نام دقیق متفاوت بود، فایل با شماره مشابه پیدا می‌شود.
    patterns = [
        f"{number}_*.webp",
        f"{number}*.webp",
    ]

    for folder in (ASSETS_DIR, ROOT):
        if not folder.is_dir():
            continue

        for pattern in patterns:
            matches = sorted(folder.glob(pattern))
            if matches:
                return matches[0]

    return None


def detect_sticker(text: str):
    normalized = normalize_text(text)

    for number, config in REACTIONS.items():
        for keyword in config["keywords"]:
            if normalize_text(keyword) in normalized:
                return number

    return None


@router.message(Command("reactions_on"))
async def reactions_on(message: Message):
    global _enabled
    _enabled = True
    await message.answer("SHION Smart Reactions: ON")


@router.message(Command("reactions_off"))
async def reactions_off(message: Message):
    global _enabled
    _enabled = False
    await message.answer("SHION Smart Reactions: OFF")


@router.message(Command("reactions_status"))
async def reactions_status(message: Message):
    status = "ON" if _enabled else "OFF"
    await message.answer(f"SHION Smart Reactions: {status}")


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

    number = detect_sticker(message.text)
    if not number:
        return

    user_id = message.from_user.id if message.from_user else message.chat.id
    now = time.monotonic()

    previous = _last_reaction.get(user_id, 0)
    if now - previous < COOLDOWN_SECONDS:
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
