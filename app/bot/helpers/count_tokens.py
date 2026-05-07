from asyncio.log import logger
from app.bot.database.session import async_session
from app.bot.database.repos.recurring_profile_repo import RecurringProfileRepo

async def add_period_tokens_bg(tg_id: int, total_tokens: int) -> None:
    if not total_tokens or total_tokens <= 0:
        return
    try:
        async with async_session() as session:
            repo = RecurringProfileRepo(session)
            await repo.add_tokens_used_in_period(tg_id=tg_id, total_tokens=total_tokens)
    except Exception:
        logger.exception("Failed to add token usage to recurring_profile: tg_id=%s", tg_id)
