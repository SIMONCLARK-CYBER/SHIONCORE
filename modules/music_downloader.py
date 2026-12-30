
import asyncio
import ipaddress
import json
import logging
import os
import socket
import tempfile

from pathlib import Path
from urllib.parse import urlparse, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile


router = Router(name="music_downloader")
logger = logging.getLogger("SHION_CORE.music_downloader")

MAX_FILE_SIZE = 40 * 1024 * 1024
DOWNLOAD_TIMEOUT = 90

AUDIO_EXTENSIONS = {
    ".mp3", ".m4a", ".wav", ".flac",
    ".ogg", ".opus", ".aac", ".wma",
}

AUDIO_MIME_TYPES = {
    "audio/mpeg",
    "audio/mp4",
    "audio/aac",
    "audio/wav",
    "audio/x-wav",
    "audio/flac",
    "audio/ogg",
    "audio/opus",
    "audio/x-ms-wma",
}


def validate_url(url: str) -> str:
    parsed = urlparse(url.strip())

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS links are supported.")

    if not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Invalid or unsupported URL.")

    try:
        addresses = socket.getaddrinfo(
            parsed.hostname,
            parsed.port or (443 if parsed.scheme == "https" else 80),
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror:
        raise ValueError("Could not resolve the server.")

    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])

        if not ip.is_global:
            raise ValueError("This server address is not allowed.")

    return url.strip()


def search_itunes(query: str) -> list[dict]:
    url = (
        "https://itunes.apple.com/search"
        f"?term={quote(query)}&entity=song&limit=8"
    )

    request = Request(
        url,
        headers={"User-Agent": "SHION-CORE/1.0"},
    )

    with urlopen(request, timeout=20) as response:
        data = json.loads(response.read(2 * 1024 * 1024))

    results = []

    for item in data.get("results", []):
        preview = item.get("previewUrl")

        if not preview:
            continue

        results.append({
            "track": item.get("trackName", "Unknown"),
            "artist": item.get("artistName", "Unknown"),
            "album": item.get("collectionName", "Unknown"),
            "preview": preview,
            "link": item.get("trackViewUrl", ""),
        })

    return results


def download_file(url: str, destination: str) -> tuple[str, str]:
    request = Request(
        url,
        headers={"User-Agent": "SHION-CORE/1.0"},
    )

    with urlopen(request, timeout=DOWNLOAD_TIMEOUT) as response:
        final_url = response.geturl()

        if urlparse(final_url).hostname != urlparse(url).hostname:
            raise ValueError("Redirect to another host is not allowed.")

        content_type = (
            response.headers.get_content_type() or ""
        ).lower()

        filename = Path(
            urlparse(final_url).path
        ).name or "audio"

        extension = Path(filename).suffix.lower()

        if (
            content_type not in AUDIO_MIME_TYPES
            and extension not in AUDIO_EXTENSIONS
        ):
            raise ValueError("Unsupported audio file.")

        content_length = response.headers.get("Content-Length")

        if content_length:
            try:
                if int(content_length) > MAX_FILE_SIZE:
                    raise ValueError("File exceeds the 40 MB limit.")
            except ValueError as exc:
                if "40 MB" in str(exc):
                    raise

        total = 0

        with open(destination, "wb") as output:
            while True:
                chunk = response.read(64 * 1024)

                if not chunk:
                    break

                total += len(chunk)

                if total > MAX_FILE_SIZE:
                    raise ValueError("File exceeds the 40 MB limit.")

                output.write(chunk)

    if total == 0:
        raise ValueError("The downloaded file is empty.")

    return filename, content_type


@router.message(Command("music_search"))
async def music_search_command(message: Message):
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) < 2 or not parts[1].strip():
        await message.answer(
            "Usage:\n/music_search song name"
        )
        return

    query = parts[1].strip()
    status = await message.answer("Searching music...")

    try:
        results = await asyncio.to_thread(search_itunes, query)

        if not results:
            await status.edit_text("No results found.")
            return

        lines = ["🎵 **SHION CORE MUSIC SEARCH**\n"]

        for index, item in enumerate(results, start=1):
            lines.append(
                f"{index}. **{item['track']}**\n"
                f"Artist: {item['artist']}\n"
                f"Album: {item['album']}\n"
                f"Preview: {item['preview']}\n"
                f"Official page: {item['link'] or 'Unavailable'}"
            )

        await status.edit_text(
            "\n\n".join(lines),
            parse_mode="Markdown",
            disable_web_page_preview=True,
        )

    except Exception:
        logger.exception("Music search failed")
        await status.edit_text(
            "Music search is temporarily unavailable."
        )


@router.message(Command("download"))
async def download_command(message: Message):
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2:
        await message.answer(
            "Send a direct audio URL that you own "
            "or have permission to download:\n\n"
            "/download https://example.com/audio.mp3"
        )
        return

    status = await message.answer("Preparing audio download...")
    temp_path = None

    try:
        url = validate_url(parts[1].strip())

        with tempfile.NamedTemporaryFile(
            suffix=".audio",
            delete=False,
        ) as temp:
            temp_path = temp.name

        filename, _ = await asyncio.to_thread(
            download_file,
            url,
            temp_path,
        )

        await status.edit_text("Uploading audio...")

        await message.answer_audio(
            audio=FSInputFile(temp_path, filename=filename),
            caption="Powered by SHION CORE",
        )

        await status.delete()

    except (ValueError, HTTPError, URLError, TimeoutError) as exc:
        logger.warning("Audio download failed: %s", exc)
        await status.edit_text(f"Download failed: {exc}")

    except Exception:
        logger.exception("Unexpected downloader error")
        await status.edit_text(
            "Download failed due to an internal error."
        )

    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                logger.warning("Temporary file cleanup failed.")
