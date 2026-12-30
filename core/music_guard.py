
import asyncio
import time
from collections import defaultdict, deque

from app.config import settings


_download_semaphore = asyncio.Semaphore(
    settings.MUSIC_MAX_CONCURRENT
)

_user_requests = defaultdict(deque)
_user_locks = defaultdict(asyncio.Lock)


async def acquire_download(user_id: int) -> bool:
    async with _user_locks[user_id]:
        now = time.monotonic()
        requests = _user_requests[user_id]

        while (
            requests
            and now - requests[0] > settings.MUSIC_DOWNLOAD_WINDOW
        ):
            requests.popleft()

        if len(requests) >= settings.MUSIC_USER_LIMIT:
            return False

        requests.append(now)
        return True


def download_slot():
    return _download_semaphore


def get_download_limits() -> dict:
    return {
        "max_concurrent": settings.MUSIC_MAX_CONCURRENT,
        "user_limit": settings.MUSIC_USER_LIMIT,
        "window": settings.MUSIC_DOWNLOAD_WINDOW,
        "max_file_size": settings.MUSIC_MAX_FILE_SIZE,
        "timeout": settings.MUSIC_DOWNLOAD_TIMEOUT,
    }
