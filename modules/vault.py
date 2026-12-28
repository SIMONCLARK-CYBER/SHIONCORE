
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()
vault_data = {}


@router.message(Command("vault_save"))
async def vault_save(message: Message):
    content = message.text.partition(" ")[2].strip()

    if not content:
        await message.answer("Usage: /vault_save TEXT")
        return

    user_id = message.from_user.id
    vault_data.setdefault(user_id, []).append(content)

    await message.answer("Vault item saved.")


@router.message(Command("vault_list"))
async def vault_list(message: Message):
    items = vault_data.get(message.from_user.id, [])

    if not items:
        await message.answer("Vault is empty.")
        return

    await message.answer(
        "YOUR VAULT\n\n" + "\n\n".join(
            f"{i}. {item}" for i, item in enumerate(items, 1)
        )
    )
