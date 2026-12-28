
import logging

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, ReactionTypeEmoji
from aiogram.exceptions import TelegramAPIError

router = Router(name="smart_reactions")
logger = logging.getLogger("SHION_CORE.smart_reactions")

THANKS_WORDS = (
    "مرسی",
    "ممنون",
    "متشکرم",
    "سپاس",
    "دمت گرم",
    "خیلی ممنون",
    "thanks",
    "thank you",
    "thx",
)


def normalize_text(text: str) -> str:
    return (
        text.lower()
        .replace("ي", "ی")
        .replace("ك", "ک")
        .strip()
    )


def is_thanks(text: str) -> bool:
    normalized = normalize_text(text)
    return any(word in normalized for word in THANKS_WORDS)


async def apply_heart(message: Message) -> tuple[bool, str]:
    try:
        result = await message.bot.set_message_reaction(
            chat_id=message.chat.id,
            message_id=message.message_id,
            reaction=[ReactionTypeEmoji(emoji="❤️")],
            is_big=False,
        )
        return bool(result), "OK"

    except TelegramAPIError as error:
        logger.exception("SHION reaction API error")
        return False, str(error)

    except Exception as error:
        logger.exception("Unexpected SHION reaction error")
        return False, str(error)


@router.message(Command("reaction_test"))
async def reaction_test(message: Message):
    success, detail = await apply_heart(message)

    if success:
        await message.answer("SHION reaction test: SUCCESS ❤️")
    else:
        await message.answer(
            "SHION reaction test: FAILED\n"
            f"Telegram error: {detail[:800]}"
        )


@router.message(F.text & ~F.text.startswith("/"))
async def smart_reaction_handler(message: Message):
    if not message.from_user or message.from_user.is_bot:
        return

    if not is_thanks(message.text or ""):
        return

    success, detail = await apply_heart(message)

    if not success:
        logger.error("Could not react to thanks message: %s", detail)
