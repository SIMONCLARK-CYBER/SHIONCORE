import json
from typing import Any

from core.redis import get_redis


CACHE_PREFIX = "shion:"
DEFAULT_TTL = 300


async def set_cache(
    key: str,
    value: Any,
    ttl: int = DEFAULT_TTL,
):
    if not key.strip():
        raise ValueError("Cache key cannot be empty")

    if not isinstance(ttl, int) or ttl < 1:
        raise ValueError("TTL must be a positive integer")

    redis = get_redis()

    await redis.set(
        f"{CACHE_PREFIX}{key}",
        json.dumps(value, ensure_ascii=False),
        ex=ttl,
    )


async def get_cache(key: str):
    redis = get_redis()

    value = await redis.get(f"{CACHE_PREFIX}{key}")

    if value is None:
        return None

    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return None


async def delete_cache(key: str):
    redis = get_redis()
    await redis.delete(f"{CACHE_PREFIX}{key}")


async def clear_cache():
    redis = get_redis()

    cursor = 0
    pattern = f"{CACHE_PREFIX}*"

    while True:
        cursor, keys = await redis.scan(
            cursor=cursor,
            match=pattern,
            count=200,
        )

        if keys:
            await redis.delete(*keys)

        if cursor == 0:
            break


async def cache_exists(key: str) -> bool:
    redis = get_redis()

    return bool(
        await redis.exists(f"{CACHE_PREFIX}{key}")
    )