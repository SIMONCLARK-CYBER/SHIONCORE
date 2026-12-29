
import html
import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import text

from app.config import settings
from database.database import SessionLocal

router = Router(name="plugin_manager")
logger = logging.getLogger("SHION_CORE.plugins")


async def ensure_table():
    async with SessionLocal() as session:
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS shion_plugins (
                id BIGSERIAL PRIMARY KEY,
                name VARCHAR(100) UNIQUE NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                enabled BOOLEAN NOT NULL DEFAULT TRUE,
                created_by BIGINT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """))
        await session.commit()


def is_admin(user_id: int) -> bool:
    return user_id in settings.admins


@router.message(Command("plugins"))
async def list_plugins(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(text("""
            SELECT id, name, description, enabled
            FROM shion_plugins
            ORDER BY id DESC
        """))
        plugins = result.mappings().all()

    if not plugins:
        await message.answer("No plugins registered.")
        return

    lines = ["<b>SHION CORE | Plugin Manager</b>\n"]

    for plugin in plugins:
        status = "ON" if plugin["enabled"] else "OFF"
        lines.append(
            f"#{plugin['id']} | <b>{html.escape(plugin['name'])}</b>\n"
            f"Status: {status}\n"
            f"{html.escape(plugin['description'])}\n"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("plugin_add"))
async def add_plugin(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    parts = (message.text or "").split(maxsplit=2)

    if len(parts) < 3:
        await message.answer(
            "Usage:\n/plugin_add name description"
        )
        return

    name, description = parts[1], parts[2]

    if len(name) > 100 or len(description) > 1000:
        await message.answer("Plugin name or description is too long.")
        return

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                INSERT INTO shion_plugins
                    (name, description, created_by)
                VALUES
                    (:name, :description, :created_by)
                ON CONFLICT (name) DO NOTHING
            """),
            {
                "name": name,
                "description": description,
                "created_by": message.from_user.id,
            },
        )
        await session.commit()

    if result.rowcount:
        await message.answer("Plugin registered successfully.")
    else:
        await message.answer("A plugin with this name already exists.")


@router.message(Command("plugin_enable"))
async def enable_plugin(message: Message):
    await set_plugin_state(message, True)


@router.message(Command("plugin_disable"))
async def disable_plugin(message: Message):
    await set_plugin_state(message, False)


async def set_plugin_state(message: Message, enabled: bool):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    parts = (message.text or "").split(maxsplit=1)

    if len(parts) < 2:
        await message.answer(
            "Usage: /plugin_enable name\n"
            "or /plugin_disable name"
        )
        return

    name = parts[1].strip()

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                UPDATE shion_plugins
                SET enabled = :enabled
                WHERE name = :name
            """),
            {"enabled": enabled, "name": name},
        )
        await session.commit()

    if result.rowcount:
        status = "enabled" if enabled else "disabled"
        await message.answer(f"Plugin {html.escape(name)} {status}.")
    else:
        await message.answer("Plugin not found.")


@router.message(Command("plugin_remove"))
async def remove_plugin(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    parts = (message.text or "").split(maxsplit=1)

    if len(parts) < 2:
        await message.answer("Usage: /plugin_remove name")
        return

    name = parts[1].strip()

    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("""
                DELETE FROM shion_plugins
                WHERE name = :name
            """),
            {"name": name},
        )
        await session.commit()

    if result.rowcount:
        await message.answer(f"Plugin {html.escape(name)} removed.")
    else:
        await message.answer("Plugin not found.")
