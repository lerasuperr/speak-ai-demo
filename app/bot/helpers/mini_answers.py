import asyncio
from datetime import date
import logging
from pathlib import Path
from typing import Literal, Optional, TypedDict
from aiogram.types import Message, FSInputFile
from app.bot.handlers.const import COMMUNICATION_OPTION_TXT
from app.bot.helpers.const import AMOUNT_MONTH, AMOUNT_MONTH_FOR_YEAR, AMOUNT_YEAR, LIMIT_TXT, PREMIUM_FALSE, PREMIUM_TXT, START_MESSAGE, TERMS_URL, USER_DEFAULT_TXT, VOICE_TXT
from app.bot.helpers.helpers_for_generation import store_pair_task
from app.bot.helpers.housekeeping import register_and_attach_kb
from app.bot.keyboards.keyboards import kb
from app.bot.utils.date import format_dmy, is_subscription_active

PlanKey = Literal["month", "year"]

log = logging.getLogger(__name__)

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
VOICE_PATH = ASSETS_DIR / "start_voice.ogg"

class PlanCfg(TypedDict, total=False):
    title: str
    amount: int
    period_days: int
    price_suffix: Optional[str] 

PLANS: dict[PlanKey, PlanCfg] = {
    "month": {
        "title": "Месячная подписка",
        "amount": AMOUNT_MONTH,
        "period_days": 30,
    },
    "year": {
        "title": "Годовая подписка",
        "amount": AMOUNT_YEAR,
        "period_days": 365,
        "price_suffix": f" ({AMOUNT_MONTH_FOR_YEAR}₽/мес.)",
    },
}

def premium_false() -> str:
    return f"{PREMIUM_FALSE}{PREMIUM_TXT}"

def limit_txt() -> str:
    return f"{LIMIT_TXT}{PREMIUM_TXT}"

def premium_true(subscription: str) -> str:
    return f"— Ваша подписка активна до {format_dmy(subscription)}.\n\n"

def premium_info(is_active: bool, subscription_end: date | None) -> str:
    return f"<b>Подписка:</b>\n\n{premium_true(subscription_end) if is_active and subscription_end else premium_false()}"

async def send_delayed_voice(message: Message, delay: int = 3):
    await asyncio.sleep(delay)

    if not VOICE_PATH.exists():
        log.error("Voice file not found: %s (cwd=%s)", VOICE_PATH, Path.cwd())
        return
    
    voice = FSInputFile(str(VOICE_PATH))

    try:
        sent = await message.answer_voice(voice)
    except Exception:
        log.exception("Failed to send delayed voice")
    
    if sent is not None:
        asyncio.create_task(register_and_attach_kb(sent, VOICE_TXT))
        asyncio.create_task(store_pair_task(message.chat.id, USER_DEFAULT_TXT, VOICE_TXT))

async def send_greeting(message: Message, start: bool, subscription_end: date | None) -> None:
    await message.answer(START_MESSAGE)
    if start or not is_subscription_active(subscription_end):
        asyncio.create_task(send_delayed_voice(message, delay=3))
    else:
        await message.answer(COMMUNICATION_OPTION_TXT,
                             parse_mode="html",
                             reply_markup=await kb.communication(True))

def plan_text(kind: PlanKey) -> str:
    cfg = PLANS[kind]
    price = f"{cfg['amount']}₽"
    if cfg.get("price_suffix"):
        price += cfg["price_suffix"]

    return (
        "<b>Оплата подписки</b>\n\n"
        f"План: <b>{cfg['title']}</b>\n"
        f"Стоимость: <b>{price}</b>\n"
        f"Период: <b>{cfg['period_days']} дней</b>\n\n"
        "После оплаты подписка будет автоматически продлеваться.\n\n"
        f"При оплате вы соглашаетесь с <a href='{TERMS_URL}'>условиями использования</a>."
    )

def plan_amount(kind: PlanKey) -> int:
    return PLANS[kind]["amount"]

def successful_payment(plan_txt): 
    return f"Подписка на {plan_txt} успешно оформлена!"

def plan_end(plan: str) -> str:
    return "месяц" if plan == "month" else "год"
