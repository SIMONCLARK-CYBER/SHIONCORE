
import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

logger = logging.getLogger("SHION_CORE.tasks")

_tasks: dict[str, asyncio.Task] = {}


async def _run_task(
    name: str,
    callback: Callable[[], Awaitable[Any]],
    interval: int,
):
    while True:
        try:
            await callback()

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception(
                "Background task failed: %s",
                name,
            )

        await asyncio.sleep(interval)


def start_task(
    name: str,
    callback: Callable[[], Awaitable[Any]],
    interval: int = 60,
) -> bool:
    if not name or interval < 1:
        raise ValueError("Invalid task configuration")

    existing = _tasks.get(name)

    if existing and not existing.done():
        return False

    _tasks[name] = asyncio.create_task(
        _run_task(name, callback, interval),
        name=f"shion:{name}",
    )

    logger.info("Background task started: %s", name)
    return True


async def stop_task(name: str) -> bool:
    task = _tasks.pop(name, None)

    if task is None:
        return False

    task.cancel()

    try:
        await task
    except asyncio.CancelledError:
        pass

    logger.info("Background task stopped: %s", name)
    return True


async def stop_all_tasks():
    names = list(_tasks)

    for name in names:
        await stop_task(name)


def get_running_tasks() -> list[str]:
    return [
        name
        for name, task in _tasks.items()
        if not task.done()
    ]
