import asyncio
import time
from typing import Optional, Tuple

from aiogram.types import Message
from app.bot.database.repos.recurring_profile_repo import RecurringProfileRepo
from app.bot.helpers.const import SUPPORT_AFTER_2, SUPPORT_AFTER_4
from app.bot.helpers.mini_answers import premium_info
from app.bot.prompts.build import build_prompt, get_start
from app.bot.prompts.classes import Difficulty, LevelPrompts
from app.bot.prompts.free_comm import LEVEL_PROMPTS
from app.bot.services.user_service import UserProfile
from aiogram.types import InlineKeyboardMarkup
from app.bot.keyboards.keyboards import kb
from app.bot.utils.date import is_subscription_active

async def _get_level(level: str) -> LevelPrompts:
    diff = Difficulty(level.lower().strip())
    return LEVEL_PROMPTS[diff]

async def pick_prompts(current_level: str,
                       start: bool,
                       current_topic: Optional[str]) -> Tuple[str, Optional[str]]:
    level = Difficulty(current_level.lower().strip())

    if current_topic:
        system_prompt = await build_prompt(current_topic, level)
        start_prompt = await get_start(current_topic) if start else None
        return system_prompt, start_prompt

    level_prompt = await _get_level(current_level)
    return level_prompt.system, (level_prompt.start if start else None)

async def build_premium_view(user_profile: UserProfile, 
                             recurring_repo: RecurringProfileRepo
                             ) -> Tuple[str, Optional[InlineKeyboardMarkup]]:
    is_active = is_subscription_active(user_profile.subscription_end)
    text = premium_info(is_active, user_profile.subscription_end)

    if not is_active:
        return text, await kb.plan()

    has_autopay = await recurring_repo.has_active(user_profile.tg_id)
    if has_autopay:
        return text, await kb.cancel_subscription()

    return text, None

async def sleep_remaining(start_monotonic: float, seconds: float) -> None:
    remaining = seconds - (time.monotonic() - start_monotonic)
    if remaining > 0:
        await asyncio.sleep(remaining)

async def wait_not_before(not_before: float | None):
    if not_before is None:
        return
    remaining = not_before - time.monotonic()
    if remaining > 0:
        await asyncio.sleep(remaining)

async def maybe_send_support_reply(message: Message, limit: int) -> Optional[float]:
    if limit == 4:
        await asyncio.sleep(3)
        await message.answer(SUPPORT_AFTER_2, reply_to_message_id=message.message_id)
        return time.monotonic()

    if limit == 2:
        await asyncio.sleep(3)
        await message.answer(SUPPORT_AFTER_4, reply_to_message_id=message.message_id)
        return time.monotonic()

    return None