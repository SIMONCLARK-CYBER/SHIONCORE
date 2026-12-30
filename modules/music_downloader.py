
import asyncio
import ipaddress
import logging
import os
import tempfile
import socket

from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile

from app.config import settings
from core.music_guard import acquire_download, download_slot
from core.music_metadata import normalize_metadata, metadata_caption
from modules.music_history import record_download, get_download_history


router = Router(name="music_downloader")
logger = logging.getLogger("SHION_CORE.music_downloader")


def validate_url(url: str) -> str:
    parsed = urlparse(url.strip())

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS links are supported.")

    if not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Invalid URL.")

    addresses = socket.getaddrinfo(
        parsed.hostname,
        parsed.port or (443 if parsed.scheme == "https" else 80),
        type=socket.SOCK_STREAM,
    )

    if not addresses:
        raise ValueError("Server unavailable.")

    for address in addresses:
        if not ipaddress.ip_address(address[4][0]).is_global:
            raise ValueError("Server address is not allowed.")

    return url.strip()


def download_file(url: str, destination: str) -> str:
    request = Request(
        url,
        headers={"User-Agent": "SHION-CORE/1.0"},
    )

    with urlopen(
        request,
        timeout=settings.MUSIC_DOWNLOAD_TIMEOUT,
    ) as response:

        final_url = response.geturl()

        if urlparse(final_url).hostname != urlparse(url).hostname:
            raise ValueError("Cross-host redirect rejected.")

        content_type = (
            response.headers.get_content_type() or ""
        ).lower()

        filename = Path(
            urlparse(final_url).path
        ).name or "audio"

        extension = Path(filename).suffix.lower()

        allowed_extensions = {
            ".mp3", ".m4a", ".wav", ".flac",
            ".ogg", ".opus", ".aac", ".wma",
        }

        allowed_mimes = {
            "audio/mpeg", "audio/mp4", "audio/aac",
            "audio/wav", "audio/x-wav", "audio/flac",
            "audio/ogg", "audio/opus", "audio/x-ms-wma",
        }

        if (
            content_type not in allowed_mimes
            and extension not in allowed_extensions
        ):
            raise ValueError("Unsupported audio file.")

        total = 0

        with open(destination, "wb") as output:
            while True:
                chunk = response.read(65536)

                if not chunk:
                    break

                total += len(chunk)

                if total > settings.MUSIC_MAX_FILE_SIZE:
                    raise ValueError("File size limit exceeded.")

                output.write(chunk)

    if total == 0:
        raise ValueError("Empty audio file.")

    return filename


@router.message(Command("download"))
async def download_command(message: Message):
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2:
        await message.answer(
            "Usage:\n"
            "/download https://example.com/audio.mp3"
        )
        return

    user_id = message.from_user.id

    if not await acquire_download(user_id):
        await message.answer(
            "Download limit reached. Try again later."
        )
        return

    status = await message.answer("Preparing download...")
    temp_path = None

    try:
        url = validate_url(parts[1])

        with tempfile.NamedTemporaryFile(
            suffix=".audio",
            delete=False,
            dir=settings.STORAGE_PATH,
        ) as temp:
            temp_path = temp.name

        async with download_slot():
            filename = await asyncio.to_thread(
                download_file,
                url,
                temp_path,
            )

            metadata = normalize_metadata({
                "title": Path(filename).stem,
                "artist": "Unknown Artist",
                "source": "direct",
            })

            await status.edit_text("Uploading audio...")

            await message.answer_audio(
                audio=FSInputFile(
                    temp_path,
                    filename=filename,
                ),
                caption=metadata_caption(metadata),
            )

        await record_download(
            user_id=user_id,
            title=metadata.title,
            artist=metadata.artist,
            source="direct",
        )

        await status.delete()

    except (ValueError, HTTPError, URLError, TimeoutError) as exc:
        logger.warning("Download failed: %s", exc)
        await status.edit_text(f"Download failed: {exc}")

    except Exception:
        logger.exception("Unexpected downloader error")
        await status.edit_text("Internal download error.")

    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                logger.warning("Temporary file cleanup failed.")


@router.message(Command("music_history"))
async def music_history_command(message: Message):
    try:
        records = await get_download_history(
            message.from_user.id,
            limit=15,
        )

        if not records:
            await message.answer("Your download history is empty.")
            return

        lines = ["🎵 SHION CORE — DOWNLOAD HISTORY"]

        for index, item in enumerate(records, start=1):
            date = (
                item.created_at.strftime("%Y-%m-%d %H:%M")
                if item.created_at
                else "Unknown date"
            )

            lines.append(
                f"\n{index}. {item.title}\n"
                f"Artist: {item.artist}\n"
                f"Date: {date}"
            )

        await message.answer("\n".join(lines))

    except Exception:
        logger.exception("Music history retrieval failed")
        await message.answer("Could not load download history.")
