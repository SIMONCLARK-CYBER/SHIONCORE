
from core.redis import get_redis


PREFIX = "shion:feature:"


DEFAULT_FEATURES = {
    "graph": True,
    "memory": True,
    "flow": True,
    "vault": True,
    "radar": True,
    "lab": True,
    "agents": True,
    "download": True,
}


async def is_feature_enabled(name: str) -> bool:
    if name not in DEFAULT_FEATURES:
        return False

    value = await get_redis().get(f"{PREFIX}{name}")

    if value is None:
        return DEFAULT_FEATURES[name]

    return value == "1"


async def set_feature(name: str, enabled: bool):
    if name not in DEFAULT_FEATURES:
        raise ValueError("Unknown feature")

    await get_redis().set(
        f"{PREFIX}{name}",
        "1" if enabled else "0",
    )


async def reset_feature(name: str):
    if name not in DEFAULT_FEATURES:
        raise ValueError("Unknown feature")

    await get_redis().delete(f"{PREFIX}{name}")


async def get_all_features() -> dict:
    result = {}

    for name in DEFAULT_FEATURES:
        result[name] = await is_feature_enabled(name)

    return result
