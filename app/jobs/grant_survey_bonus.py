import argparse
import asyncio
import logging
from datetime import date
from typing import Optional

from aiogram import Bot

from app.bot.helpers.mini_answers import plan_end
from app.config.settings import settings
from app.bot.database.session import async_session
from app.jobs.common import safe_telegram_call
from app.bot.utils.date import parse_dmy, format_dmy, calc_end_from_start, today_str
from app.bot.services.user_service import UserService
from app.bot.database.repos.user_repo import UserRepo
from app.jobs.send_config import survey_bonus

def parse_start_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    value = value.strip()
    if not value:
        return None
    try:
        return parse_dmy(value)
    except Exception:
        return None


def build_text(end: date, plan: str, custom_tpl: Optional[str] = None) -> str:
    end_str = format_dmy(end) or end.strftime("%d.%m.%Y")
    if custom_tpl:
        return custom_tpl.format(end=end_str)
    return survey_bonus(plan_end(plan))
    
async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tg-id", type=int, default=333625184, help="Telegram user id (tg_id)")
    parser.add_argument("--plan", choices=["month", "year"], default="month")

    parser.add_argument(
        "--start-date",
        type=str,
        default=None,
        help='Format "dd.mm.YYYY".',
    )

    parser.add_argument(
        "--no-extend",
        action="store_true",
        help="Do not extend from active subscription_end; always start from start-date/today.",
    )

    parser.add_argument(
        "--preview",
        action="store_true",
        help="Preview only: do not send messages and do not write to DB.",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not actually call Telegram API (safe_telegram_call will simulate). DB will be updated.",
    )

    parser.add_argument(
        "--message",
        type=str,
        default=None,
        help='Custom message template. You can use "{end}" placeholder.',
    )

    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

    if args.tg_id <= 0:
        logging.error("--tg-id must be positive integer")
        return

    start = parse_start_date(args.start_date)
    if args.start_date and start is None:
        logging.error('Invalid --start-date. Expected format "dd.mm.YYYY"')
        return

    if start is None:
        start = parse_dmy(today_str())
        if start is None:
            logging.error("Failed to get today date")
            return

    bot = Bot(token=settings.tg_token)

    try:
        async with async_session() as session:
            repo = UserRepo(session)
            row = await repo.fetch_by_tg_id(args.tg_id)
            if not row:
                logging.error("User not found: tg_id=%s", args.tg_id)
                return

            current_end: Optional[date] = getattr(row, "subscription_end", None)
            current_plan: Optional[str] = getattr(row, "subscription_plan", None)

            if (not args.no_extend) and current_end and current_end >= start:
                start_effective = current_end
                extend_note = f"extend from current subscription_end={format_dmy(current_end)}"
            else:
                start_effective = start
                extend_note = f"start from {format_dmy(start_effective)}"

            preview_end = calc_end_from_start(start_effective, args.plan)

            logging.info("Found user tg_id=%s", args.tg_id)
            logging.info("Current: subscription_end=%s subscription_plan=%s", current_end, current_plan)
            logging.info("New: plan=%s, %s -> new_end=%s", args.plan, extend_note, format_dmy(preview_end))

            if args.preview:
                logging.info("PREVIEW: no DB update, no Telegram send")
                return

            user_service = UserService(session)
            profile = await user_service.update_subscription(args.tg_id, start_effective, args.plan)

            new_end: Optional[date] = getattr(profile, "subscription_end", None)
            if not new_end:
                logging.error("Unexpected: subscription_end is None after update")
                return

        text = build_text(new_end, args.plan, args.message)

        status, err, _ = await safe_telegram_call(
            lambda: bot.send_message(chat_id=args.tg_id, text=text, parse_mode="HTML"),
            dry_run=args.dry_run,
        )

        if status == "sent":
            logging.info("Message sent to tg_id=%s", args.tg_id)
        elif status == "blocked":
            logging.warning("User blocked bot: tg_id=%s (subscription already granted)", args.tg_id)
        else:
            logging.error("Failed to send message: %s (subscription already granted)", err)

    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
