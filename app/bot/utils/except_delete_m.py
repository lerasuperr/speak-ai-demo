import asyncio
import logging
from contextlib import suppress
from aiogram.exceptions import (TelegramBadRequest,      
                                TelegramForbiddenError,  
                                TelegramNotFound,        
                                TelegramRetryAfter,       
                                TelegramAPIError,         
                                )

logger = logging.getLogger(__name__)

async def safe_delete(bot, chat_id: int, message_id: int) -> None:
    try:
        await bot.delete_message(chat_id, message_id)

    except (TelegramBadRequest, TelegramForbiddenError, TelegramNotFound):
        return

    except TelegramRetryAfter as e:
        await asyncio.sleep(e.retry_after)
        with suppress(TelegramBadRequest, TelegramForbiddenError, TelegramNotFound):
            await bot.delete_message(chat_id, message_id)

    except TelegramAPIError as e:
        logger.warning("Telegram API error on delete_message(%s,%s): %s", chat_id, message_id, e)

    except Exception:
        logger.exception("Unexpected error on delete_message(chat_id=%s, message_id=%s)", chat_id, message_id)
