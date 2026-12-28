import logging

from aiogram import Router, F
from aiogram.types import Message, ReactionTypeEmoji
from aiogram.exceptions import TelegramAPIError

router = Router(name="smart_reactions")
logger = logging.getLogger("SHION_CORE.smart_reactions")

REACTIONS = {
    "❤️": [
        "مرسی",
        "ممنون",
        "متشکرم",
        "سپاس",
        "دمت گرم",
        "خیلی ممنون",
        "thanks",
        "thank you",
        "thx",
    ],
}


def normalize_text(text: str) -> str:
    text = text.lower().strip()
    text = text.replace("ي", "ی")
    text = text.replace("ك", "ک")
    text = " ".join(text.split())
    return text


def detect_reaction(text: str):
    normalized = normalize_text(text)

    for emoji, phrases in REACTIONS.items():
        for phrase in phrases:
            if phrase in normalized:
                return emoji

    return None


@router.message(F.text & ~F.text.startswith("/"))
async def smart_reaction_handler(message: Message):
    if not message.from_user or message.from_user.is_bot:
        return

    emoji = detect_reaction(message.text)

    if not emoji:
        return

    try:
        await message.bot.set_message_reaction(
            chat_id=message.chat.id,
            message_id=message.message_id,
            reaction=[
                ReactionTypeEmoji(emoji=emoji)
            ],
            is_big=False,
        )

    except TelegramAPIError:
        logger.exception(
            "Failed to react to message: chat_id=%s",
            message.chat.id,
        )