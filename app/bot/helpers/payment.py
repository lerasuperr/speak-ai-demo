import asyncio
from asyncio.log import logger
import logging
import time
from aiogram import Bot
from app.bot.database.session import async_session
from app.bot.helpers.const import TIMEOUT_PAYMENT_TXT
from app.bot.helpers.mini_answers import plan_amount, plan_end, successful_payment
from app.bot.services.user_service import UserService
from app.bot.utils.date import today_str
from app.bot.utils.payment_yookassa import check_payment
from app.bot.utils.sheets.paid_users_sheet import bg_append_payment_row
from app.bot.database.repos.recurring_profile_repo import RecurringProfileRepo

logger = logging.getLogger(__name__)

async def watch_payment(bot: Bot,
                        payment_id: str,
                        tg_id: int,
                        username: str,
                        chat_id: int,
                        plan: str,
                        user_service: UserService,): 
    """
    0–10 минут — проверка каждые 3 сек
    10–30 минут — каждые 15 сек
    30–60 минут — каждые 60 сек
    После 60 минут — сообщение о тайм-ауте и выход.
    """

    start = time.monotonic()
    deadline = start + 60 * 60 

    def current_delay(elapsed: float) -> int:
        if elapsed < 10 * 60:
            return 3
        if elapsed < 30 * 60:
            return 15
        return 60

    while True:
        result_payment = None
        try:
            result_payment = await check_payment(payment_id) 
        except Exception:
            pass

        status = getattr(result_payment, "status", None)

        if status == "succeeded":
            today = today_str()
            async with async_session() as session:
                user_service = UserService(session)
                fresh = await user_service.update_subscription(tg_id, today, plan)
            pm = getattr(result_payment, "payment_method", None)

            bg_append_payment_row(user_id=tg_id,
                                  username=username,
                                  start_date=fresh.start_date,
                                  subscription_date=today,
                                  purchase_amount=plan_amount(plan),
                                  payment_method=getattr(pm, "type", None))
            
            pm_saved = getattr(pm, "saved", False)
            pm_id = getattr(pm, "id", None)
            pm_type = getattr(pm, "type", None)

            if pm_saved and pm_id:
                try:
                    async with async_session() as session:
                        recurring_repo = RecurringProfileRepo(session)
                        await recurring_repo.upsert_recurring_profile(
                            tg_id=tg_id,
                            payment_method_id=pm_id,
                            payment_method_type=pm_type,
                            plan=plan,
                            current_period_end=fresh.subscription_end, 
                            status="active",
                        )
                except Exception:
                    logger.exception("Failed to upsert recurring_profile for tg_id=%s", tg_id)

            try:
                if not payment_id == -1:
                    await bot.send_message(chat_id, successful_payment(plan_end(plan)))
            except Exception:
                pass
            return

        if status == "canceled":
            try:
                cd = getattr(result_payment, "cancellation_details", None)
                reason = getattr(cd, "reason", None)
                party  = getattr(cd, "party",  None)
                logger.warning("payment canceled: pid=%s user=%s(%s) plan=%s reason=%s party=%s at=%s",
                           payment_id, username, tg_id, plan, reason, party, today_str(time=True))
            except Exception:
                pass
            return

        now = time.monotonic()
        if now >= deadline:
            logger.info("payment timeout: pid=%s user=%s(%s) plan=%s at=%s",
                        payment_id, username, tg_id, plan, today_str(time=True))
            try:
                await bot.send_message(chat_id, TIMEOUT_PAYMENT_TXT)
            except Exception:
                pass
            return

        await asyncio.sleep(current_delay(now - start))