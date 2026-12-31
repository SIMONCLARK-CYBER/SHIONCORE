
import asyncio
import time
from collections import deque

from app.config import settings


_download_semaphore = asyncio.Semaphore(
    settings.MUSIC_MAX_CONCURRENT
)

_user_requests: dict[int, deque] = {}
_guard_lock = asyncio.Lock()

MAX_TRACKED_USERS = 10000


async def acquire_download(user_id: int) -> bool:
    now = time.monotonic()
    window = settings.MUSIC_DOWNLOAD_WINDOW

    async with _guard_lock:
        expired_users = []

        for tracked_id, requests in _user_requests.items():
            while requests and now - requests[0] >= window:
                requests.popleft()

            if not requests:
                expired_users.append(tracked_id)

        for tracked_id in expired_users:
            del _user_requests[tracked_id]

        requests = _user_requests.get(user_id)

        if requests is None:
            if len(_user_requests) >= MAX_TRACKED_USERS:
                return False

            requests = deque()
            _user_requests[user_id] = requests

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
