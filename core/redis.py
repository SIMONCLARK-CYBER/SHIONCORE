
import json
from typing import Any

from redis.asyncio import Redis

from app.config import settings

redis_client: Redis | None = None


async def init_redis():
    global redis_client

    redis_client = Redis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
        health_check_interval=30,
    )

    await redis_client.ping()


async def close_redis():
    global redis_client

    if redis_client is not None:
        await redis_client.aclose()
        redis_client = None


def get_redis() -> Redis:
    if redis_client is None:
        raise RuntimeError("Redis is not initialized")

    return redis_client


async def cache_set(
    key: str,
    value: Any,
    ttl: int = 300,
):
    await get_redis().set(
        key,
        json.dumps(value, ensure_ascii=False),
        ex=ttl,
    )


async def cache_get(key: str):
    value = await get_redis().get(key)

    if value is None:
        return None

    return json.loads(value)


async def cache_delete(key: str):
    await get_redis().delete(key)


async def cache_exists(key: str) -> bool:
    return bool(await get_redis().exists(key))
