import asyncio
import logging
from typing import Awaitable, Callable, TypeVar, Optional

from aiogram.exceptions import TelegramRetryAfter, TelegramForbiddenError, TelegramBadRequest

T = TypeVar("T")

async def safe_telegram_call(call: Callable[[], Awaitable[T]], *,
                             dry_run: bool = False,
                             dry_run_result: Optional[T] = None) -> tuple[str, str | None, Optional[T]]:
    if dry_run:
        logging.info("[DRY RUN] Would perform telegram call")
        return "sent", None, dry_run_result

    while True:
        try:
            result = await call()
            return "sent", None, result

        except TelegramRetryAfter as e:
            wait_s = getattr(e, "retry_after", 3)
            logging.warning("RetryAfter: sleep %ss", wait_s)
            await asyncio.sleep(wait_s)

        except TelegramForbiddenError:
            return "blocked", "bot blocked by user", None

        except TelegramBadRequest as e:
            return "failed", str(e), None

        except Exception as e:
            logging.exception("Unexpected telegram error")
            return "failed", repr(e), None
