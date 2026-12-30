
import logging
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import settings


logger = logging.getLogger("SHION_CORE.redis_manager")

redis_client: Redis | None = None


async def connect_redis():
    global redis_client

    if redis_client is not None:
        try:
            await redis_client.ping()
            return redis_client
        except RedisError:
            await close_redis()

    client = Redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
        health_check_interval=30,
        max_connections=30,
    )

    try:
        await client.ping()
    except Exception:
        await client.aclose()
        logger.exception("Redis connection failed")
        raise

    redis_client = client
    logger.info("Redis connected")

    return redis_client


async def close_redis():
    global redis_client

    if redis_client is not None:
        await redis_client.aclose()
        redis_client = None
        logger.info("Redis disconnected")


def get_redis() -> Redis:
    if redis_client is None:
        raise RuntimeError("Redis is not connected")

    return redis_client


async def redis_health():
    try:
        client = get_redis()
        await client.ping()
        return True
    except Exception:
        logger.exception("Redis health check failed")
        return False


async def cache_set(
    key: str,
    value: str,
    ttl: int = 300,
):
    if ttl <= 0:
        raise ValueError("TTL must be positive")

    client = get_redis()
    await client.set(key, value, ex=ttl)


async def cache_get(key: str):
    client = get_redis()
    return await client.get(key)


async def cache_delete(key: str):
    client = get_redis()
    return await client.delete(key)


async def acquire_lock(
    name: str,
    ttl: int = 30,
) -> str | None:
    import secrets

    if ttl <= 0:
        raise ValueError("Lock TTL must be positive")

    client = get_redis()
    token = secrets.token_urlsafe(24)

    acquired = await client.set(
        f"shion:lock:{name}",
        token,
        nx=True,
        ex=ttl,
    )

    return token if acquired else None


async def release_lock(
    name: str,
    token: str,
) -> bool:
    client = get_redis()

    script = """
    if redis.call('GET', KEYS[1]) == ARGV[1] then
        return redis.call('DEL', KEYS[1])
    end
    return 0
    """

    result = await client.eval(
        script,
        1,
        f"shion:lock:{name}",
        token,
    )

    return bool(result)
