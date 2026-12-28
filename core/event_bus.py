
import asyncio
import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import Any

logger = logging.getLogger("SHION_CORE.events")

EventHandler = Callable[..., Awaitable[None]]

_handlers: dict[str, list[EventHandler]] = defaultdict(list)


def subscribe(
    event_name: str,
    handler: EventHandler,
) -> None:
    if not event_name.strip():
        raise ValueError("Event name cannot be empty")

    if handler not in _handlers[event_name]:
        _handlers[event_name].append(handler)


def unsubscribe(
    event_name: str,
    handler: EventHandler,
) -> bool:
    handlers = _handlers.get(event_name)

    if not handlers or handler not in handlers:
        return False

    handlers.remove(handler)

    if not handlers:
        _handlers.pop(event_name, None)

    return True


async def publish(
    event_name: str,
    **payload: Any,
) -> int:
    handlers = list(_handlers.get(event_name, []))

    if not handlers:
        return 0

    results = await asyncio.gather(
        *(handler(**payload) for handler in handlers),
        return_exceptions=True,
    )

    successful = 0

    for result in results:
        if isinstance(result, BaseException):
            logger.error(
                "Event handler failed: %s",
                event_name,
                exc_info=(
                    type(result),
                    result,
                    result.__traceback__,
                ),
            )
        else:
            successful += 1

    return successful


def list_events() -> dict[str, int]:
    return {
        name: len(handlers)
        for name, handlers in _handlers.items()
    }
