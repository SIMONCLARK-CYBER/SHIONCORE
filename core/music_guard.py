
import asyncio
import time
from collections import defaultdict, deque


MAX_CONCURRENT_DOWNLOADS = 3
USER_DOWNLOAD_LIMIT = 3
DOWNLOAD_WINDOW = 60

_download_semaphore = asyncio.Semaphore(MAX_CONCURRENT_DOWNLOADS)
_user_requests = defaultdict(deque)
_user_locks = defaultdict(asyncio.Lock)


async def acquire_download(user_id: int) -> bool:
    async with _user_locks[user_id]:
        now = time.monotonic()
        requests = _user_requests[user_id]

        while requests and now - requests[0] > DOWNLOAD_WINDOW:
            requests.popleft()

        if len(requests) >= USER_DOWNLOAD_LIMIT:
            return False

        requests.append(now)
        return True


async def download_slot():
    return _download_semaphore


def clear_user_download_history(user_id: int) -> None:
    _user_requests.pop(user_id, None)
    _user_locks.pop(user_id, None)
