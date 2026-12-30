import asyncio
import logging
import os
import tempfile
import ipaddress
import socket

from pathlib import Path
from urllib.parse import urlparse, unquote
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from aiogram import Router, F
from aiogram.types import Message, FSInputFile


router = Router(name="music_downloader")
logger = logging.getLogger("SHION_CORE.music_downloader")

MAX_FILE_SIZE = 40 * 1024 * 1024
DOWNLOAD_TIMEOUT = 90

AUDIO_EXTENSIONS = {
    ".mp3", ".m4a", ".wav", ".flac",
    ".ogg", ".opus", ".aac", ".wma"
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

    if not parsed.hostname:
        raise ValueError("Invalid URL.")

    if parsed.username or parsed.password:
        raise ValueError("Authenticated URLs are not supported.")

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
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise ValueError("This server address is not allowed.")

    return url.strip()


def download_file(url: str, destination: str) -> tuple[str, str]:
    request = Request(
        url,
        headers={"User-Agent": "SHION-CORE/1.0"},
    )

    with urlopen(request, timeout=DOWNLOAD_TIMEOUT) as response:
        content_type = (
            response.headers.get_content_type() or ""
        ).lower()

        final_url = response.geturl()
        if urlparse(final_url).hostname != urlparse(url).hostname:
            raise ValueError("Redirect to another host is not allowed.")

        filename = unquote(
            Path(urlparse(final_url).path).name
        )

        extension = Path(filename).suffix.lower()

        if (
            content_type not in AUDIO_MIME_TYPES
            and extension not in AUDIO_EXTENSIONS
        ):
            raise ValueError("The link does not point to a supported audio file.")

        content_length = response.headers.get("Content-Length")

        if content_length and int(content_length) > MAX_FILE_SIZE:
            raise ValueError("Audio file exceeds the 40 MB limit.")

        total = 0

        with open(destination, "wb") as output:
            while True:
                chunk = response.read(64 * 1024)

                if not chunk:
                    break

                total += len(chunk)

                if total > MAX_FILE_SIZE:
                    raise ValueError("Audio file exceeds the 40 MB limit.")

                output.write(chunk)

    if total == 0:
        raise ValueError("The downloaded file is empty.")

    return filename or "audio", content_type


@router.message(F.text.startswith("/download"))
async def download_command(message: Message):
    parts = message.text.split(maxsplit=1)

    if len(parts) != 2:
        await message.answer(
            "Send an authorized direct audio file URL:\n"
            "/download https://example.com/music.mp3"
        )
        return

    url = parts[1].strip()

    status = await message.answer("Preparing audio download...")

    temp_path = None

    try:
        url = validate_url(url)

        with tempfile.NamedTemporaryFile(
            suffix=".audio",
            delete=False,
        ) as temp:
            temp_path = temp.name

        filename, content_type = await asyncio.to_thread(
            download_file,
            url,
            temp_path,
        )

        await status.edit_text("Uploading audio to Telegram...")

        audio = FSInputFile(
            temp_path,
            filename=filename,
        )

        await message.answer_audio(
            audio=audio,
            caption="Powered by SHION CORE",
        )

        await status.delete()

    except (ValueError, HTTPError, URLError, TimeoutError) as exc:
        logger.warning("Audio download rejected or failed: %s", exc)
        await status.edit_text(f"Download failed: {exc}")

    except Exception:
        logger.exception("Unexpected music downloader error")
        await status.edit_text(
            "Download failed due to an internal error."
        )

    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                logger.warning("Could not remove temporary audio file.")