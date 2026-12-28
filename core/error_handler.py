import logging
import uuid
from aiogram import Router
from aiogram.types import ErrorEvent

logger = logging.getLogger("SHION_CORE.errors")

router = Router()


@router.errors()
async def global_error_handler(event: ErrorEvent):
    error_id = uuid.uuid4().hex[:12]

    exception = event.exception

    logger.error(
        "Unhandled bot error | error_id=%s | type=%s | message=%s",
        error_id,
        type(exception).__name__,
        str(exception),
        exc_info=(
            type(exception),
            exception,
            exception.__traceback__,
        ),
    )

    return True