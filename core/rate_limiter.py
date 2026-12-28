
import time

from core.redis import get_redis


DEFAULT_LIMIT = 10
DEFAULT_WINDOW = 60


async def check_rate_limit(
    user_id: int,
    limit: int = DEFAULT_LIMIT,
    window: int = DEFAULT_WINDOW,
) -> tuple[bool, int]:
    if user_id <= 0:
        raise ValueError("Invalid user ID")

    if limit < 1 or window < 1:
        raise ValueError("Limit and window must be positive")

    redis = get_redis()
    key = f"shion:rate_limit:{user_id}"

    now = time.time()
    current = await redis.get(key)

    if current is None:
        await redis.set(
            key,
            1,
            ex=window,
        )
        return True, limit - 1

    count = int(current)

    if count >= limit:
        ttl = await redis.ttl(key)
        return False, max(ttl, 0)

    count = await redis.incr(key)

    return True, max(limit - count, 0)
