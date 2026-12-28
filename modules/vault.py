from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, delete

from database.database import SessionLocal
from database.models import User, VaultItem
from core.security import encrypt_text, decrypt_text

router = Router(name="vault")


async def get_user(session, message):
    result = await session.execute(
        select(User).where(
            User.telegram_id == message.from_user.id
        )
    )
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        session.add(user)
        await session.flush()

    return user


@router.message(Command("vault_save"))
async def vault_save(message: Message):
    parts = message.text.split(maxsplit=2)

    if len(parts) < 3:
        await message.answer(
            "Usage:\n/vault_save Label Private text"
        )
        return

    label, content = parts[1], parts[2]

    try:
        encrypted = encrypt_text(content)
    except RuntimeError:
        await message.answer(
            "Vault is not configured. ENCRYPTION_KEY is missing."
        )
        return

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)
            session.add(
                VaultItem(
                    user_id=user.id,
                    label=label[:150],
                    encrypted_content=encrypted,
                )
            )

    await message.answer("Encrypted item saved.")


@router.message(Command("vault_list"))
async def vault_list(message: Message):
    async with SessionLocal() as session:
        user = await get_user(session, message)

        result = await session.execute(
            select(VaultItem)
            .where(VaultItem.user_id == user.id)
            .order_by(VaultItem.id.desc())
        )
        items = result.scalars().all()

    if not items:
        await message.answer("Vault is empty.")
        return

    lines = ["<b>VAULT ITEMS</b>\n"]

    for item in items:
        lines.append(f"#{item.id} — {item.label}")

    await message.answer("\n".join(lines))


@router.message(Command("vault_read"))
async def vault_read(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /vault_read ID")
        return

    item_id = int(parts[1])

    async with SessionLocal() as session:
        user = await get_user(session, message)

        result = await session.execute(
            select(VaultItem).where(
                VaultItem.id == item_id,
                VaultItem.user_id == user.id,
            )
        )
        item = result.scalar_one_or_none()

    if item is None:
        await message.answer("Item not found.")
        return

    try:
        content = decrypt_text(item.encrypted_content)
    except (RuntimeError, ValueError):
        await message.answer("Unable to decrypt this item.")
        return

    await message.answer(
        f"<b>{item.label}</b>\n\n<code>{content}</code>"
    )


@router.message(Command("vault_delete"))
async def vault_delete(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /vault_delete ID")
        return

    item_id = int(parts[1])

    async with SessionLocal() as session:
        async with session.begin():
            user = await get_user(session, message)

            result = await session.execute(
                delete(VaultItem).where(
                    VaultItem.id == item_id,
                    VaultItem.user_id == user.id,
                )
            )

    await message.answer(
        "Item deleted." if result.rowcount else "Item not found."
    )


@router.message(Command("vault"))
async def vault_help(message: Message):
    await message.answer(
        "<b>VAULT MODULE</b>\n\n"
        "/vault_save Label Text — Save encrypted text\n"
        "/vault_list — List saved items\n"
        "/vault_read ID — Read an item\n"
        "/vault_delete ID — Delete an item"
    )