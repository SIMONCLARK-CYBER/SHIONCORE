import asyncio
import ipaddress
import logging
import os
import socket
import tempfile

from pathlib import Path
from urllib.parse import urljoin, urlparse

import aiofiles
import aiohttp

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile

from app.config import settings
from core.music_guard import acquire_download, download_slot
from core.music_metadata import normalize_metadata, metadata_caption
from modules.music_history import record_download, get_download_history


router = Router(name="music_downloader")
logger = logging.getLogger("SHION_CORE.music_downloader")

ALLOWED_EXTENSIONS = {
    ".mp3", ".m4a", ".wav", ".flac",
    ".ogg", ".opus", ".aac", ".wma",
}

ALLOWED_MIMES = {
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

MAX_REDIRECTS = 3
CHUNK_SIZE = 65536


def validate_url(url: str) -> str:
    from yarl import URL

    url = url.strip()
    parsed = urlparse(url)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS links are supported.")

    if not parsed.hostname:
        raise ValueError("Invalid URL.")

    if parsed.username or parsed.password:
        raise ValueError("URL credentials are not allowed.")

    if parsed.port and not 1 <= parsed.port <= 65535:
        raise ValueError("Invalid port.")

    # aiohttp برای IP مستقیم resolver را صدا نمی‌زند، پس همین‌جا بررسی می‌شود
    try:
        ip = ipaddress.ip_address(URL(url).raw_host or "")
    except ValueError:
        return url  # نام دامنه است و PublicOnlyResolver آن را بررسی می‌کند

    ip = getattr(ip, "ipv4_mapped", None) or ip

    if not ip.is_global or ip.is_multicast:
        raise ValueError("Non-public destination rejected.")

    return url


class PublicOnlyResolver(aiohttp.abc.AbstractResolver):
    async def resolve(
        self,
        host,
        port=0,
        family=socket.AF_UNSPEC,
    ):
        loop = asyncio.get_running_loop()

        try:
            results = await loop.getaddrinfo(
                host,
                port,
                family=family,
                type=socket.SOCK_STREAM,
            )
        except OSError as exc:
            raise OSError("DNS resolution failed.") from exc

        resolved = []

        for address_family, socktype, proto, canonname, sockaddr in results:
            ip = ipaddress.ip_address(sockaddr[0])

            if not ip.is_global:
                raise OSError("Non-public destination rejected.")

            resolved.append({
                "hostname": host,
                "host": ip.compressed,
                "port": port,
                "family": address_family,
                "proto": proto,
                "flags": 0,
            })

        if not resolved:
            raise OSError("No valid destination found.")

        return resolved

    async def close(self):
        return None


async def download_file(url: str, destination: str) -> str:
    timeout = aiohttp.ClientTimeout(
        total=settings.MUSIC_DOWNLOAD_TIMEOUT
    )

    connector = aiohttp.TCPConnector(
        resolver=PublicOnlyResolver(),
        use_dns_cache=False,
        limit=1,
    )

    current_url = validate_url(url)

    async with aiohttp.ClientSession(
        timeout=timeout,
        connector=connector,
        headers={"User-Agent": "SHION-CORE/1.0"},
    ) as session:

        for redirect_count in range(MAX_REDIRECTS + 1):
            async with session.get(
                current_url,
                allow_redirects=False,
            ) as response:

                if response.status in {301, 302, 303, 307, 308}:
                    location = response.headers.get("Location")

                    if not location:
                        raise ValueError("Invalid redirect.")

                    if redirect_count >= MAX_REDIRECTS:
                        raise ValueError("Too many redirects.")

                    current_url = validate_url(
                        urljoin(current_url, location)
                    )
                    continue

                response.raise_for_status()

                content_type = (
                    response.headers.get("Content-Type", "")
                    .split(";", 1)[0]
                    .strip()
                    .lower()
                )

                filename = (
                    Path(urlparse(str(response.url)).path).name
                    or "audio"
                )

                extension = Path(filename).suffix.lower()

                if (
                    content_type not in ALLOWED_MIMES
                    and extension not in ALLOWED_EXTENSIONS
                ):
                    raise ValueError("Unsupported audio file.")

                content_length = response.headers.get("Content-Length")

                if content_length:
                    try:
                        if int(content_length) > settings.MUSIC_MAX_FILE_SIZE:
                            raise ValueError("File size limit exceeded.")
                    except ValueError as exc:
                        if str(exc) == "File size limit exceeded.":
                            raise
                        raise ValueError("Invalid content length.")

                total = 0

                async with aiofiles.open(destination, "wb") as output:
                    async for chunk in response.content.iter_chunked(CHUNK_SIZE):
                        total += len(chunk)

                        if total > settings.MUSIC_MAX_FILE_SIZE:
                            raise ValueError("File size limit exceeded.")

                        await output.write(chunk)

                if total == 0:
                    raise ValueError("Empty audio file.")

                return filename

    raise ValueError("Download failed.")


@router.message(Command("download"))
async def download_command(message: Message):
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2:
        await message.answer(
            "Usage:\n/download https://example.com/audio.mp3"
        )
        return

    user_id = message.from_user.id

    if not await acquire_download(user_id):
        await message.answer("Download limit reached. Try again later.")
        return

    status = await message.answer("Preparing download...")
    temp_path = None

    try:
        url = validate_url(parts[1])

        os.makedirs(settings.STORAGE_PATH, exist_ok=True)

        with tempfile.NamedTemporaryFile(
            suffix=".audio",
            delete=False,
            dir=settings.STORAGE_PATH,
        ) as temp:
            temp_path = temp.name

        async with download_slot():
            filename = await download_file(url, temp_path)

            metadata = normalize_metadata({
                "title": Path(filename).stem,
                "artist": "Unknown Artist",
                "source": "direct",
            })

            await status.edit_text("Uploading audio...")

            await message.answer_audio(
                audio=FSInputFile(temp_path, filename=filename),
                caption=metadata_caption(metadata),
            )

        await record_download(
            user_id=user_id,
            title=metadata.title,
            artist=metadata.artist,
            source="direct",
        )

        await status.delete()

    except (
        ValueError,
        aiohttp.ClientError,
        asyncio.TimeoutError,
        OSError,
    ) as exc:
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
                f"\n{index}. {item.title}"
                f"\nArtist: {item.artist}"
                f"\nDate: {date}"
            )

        await message.answer("\n".join(lines))

    except Exception:
        logger.exception("Music history retrieval failed")
        await message.answer("Could not load download history.")
