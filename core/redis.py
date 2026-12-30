
import json
import secrets
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import settings


redis_client: Redis | None = None


async def init_redis():
    global redis_client

    if redis_client is not None:
        try:
            await redis_client.ping()
            return
        except RedisError:
            await close_redis()

    client = Redis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
        health_check_interval=30,
        socket_connect_timeout=5,
        socket_timeout=5,
    )

    try:
        await client.ping()
    except Exception:
        await client.aclose()
        raise

    redis_client = client


async def close_redis():
    global redis_client

    if redis_client is not None:
        client = redis_client
        redis_client = None
        await client.aclose()


def get_redis() -> Redis:
    if redis_client is None:
        raise RuntimeError("Redis is not initialized")

    return redis_client


async def redis_health() -> dict:
    try:
        client = get_redis()
        latency_start = await client.ping()
        info = await client.info("server")

        return {
            "status": "online",
            "version": info.get("redis_version", "unknown"),
            "role": info.get("role", "unknown"),
            "ping": bool(latency_start),
        }

    except (RedisError, RuntimeError) as exc:
        return {
            "status": "offline",
            "error": str(exc)[:200],
        }


async def cache_set(
    key: str,
    value: Any,
    ttl: int = 300,
):
    if ttl <= 0:
        raise ValueError("TTL must be greater than zero")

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


async def acquire_lock(
    key: str,
    ttl: int = 30,
) -> str | None:
    if ttl <= 0:
        raise ValueError("Lock TTL must be greater than zero")

    token = secrets.token_urlsafe(24)

    acquired = await get_redis().set(
        f"lock:{key}",
        token,
        nx=True,
        ex=ttl,
    )

    return token if acquired else None


async def release_lock(
    key: str,
    token: str,
) -> bool:
    script = """
    if redis.call('GET', KEYS[1]) == ARGV[1] then
        return redis.call('DEL', KEYS[1])
    end
    return 0
    """

    result = await get_redis().eval(
        script,
        1,
        f"lock:{key}",
        token,
    )

    return bool(result)
