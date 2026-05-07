import argparse
import asyncio
import logging
from datetime import datetime, date
from typing import Optional

from aiogram import Bot

from sqlalchemy import select, update, func, text, or_
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.config.settings import settings
from app.bot.database.session import async_session
from app.bot.database.models import User, CampaignSend
from app.jobs.common import safe_telegram_call
from app.jobs.send_config import SURVEY_URL, SURVEY_TXT 

def build_keyboard():
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Пройти опрос", url=SURVEY_URL)]
    ])

def parse_start_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    value = value.strip()
    if not value:
        return None
    try:
        return datetime.strptime(value, "%d.%m.%Y").date()
    except ValueError:
        return None

def start_date_after(start_date_str: Optional[str], min_date: date) -> bool:
    parsed = parse_start_date(start_date_str)
    return parsed is not None and parsed > min_date

def start_date_before(start_date_str: Optional[str], max_date: date) -> bool:
    parsed = parse_start_date(start_date_str)
    return parsed is not None and parsed < max_date

async def reserve_recipient(session, tg_id: int, campaign: str, pending_ttl_hours: int = 2) -> bool:
    cutoff = func.now() - text(f"interval '{pending_ttl_hours} hours'")

    stmt = (
        pg_insert(CampaignSend)
        .values(tg_id=tg_id,
                campaign=campaign,
                status="pending",
                error=None,
                last_attempt_at=func.now(),)
        .on_conflict_do_update(
            index_elements=["tg_id", "campaign"],
            set_={
                "status": "pending",
                "error": None,
                "last_attempt_at": func.now(),
            },
            where=or_(
                CampaignSend.status == "failed",
                (CampaignSend.status == "pending") & (CampaignSend.last_attempt_at < cutoff),
            ),
        )
        .returning(CampaignSend.id)
    )

    res = await session.execute(stmt)
    row = res.first()
    await session.commit()
    return row is not None

async def would_send_without_writing(session, tg_id: int, campaign: str, pending_ttl_hours: int) -> bool:
    cutoff = func.now() - text(f"interval '{pending_ttl_hours} hours'")

    stmt = (
        select(CampaignSend.status, CampaignSend.last_attempt_at)
        .where(CampaignSend.tg_id == tg_id, CampaignSend.campaign == campaign)
        .limit(1)
    )
    row = (await session.execute(stmt)).first()
    if row is None:
        return True

    status, last_attempt_at = row
    if status == "failed":
        return True
    if status == "pending" and last_attempt_at is not None and last_attempt_at < cutoff:
        return True
    return False

async def set_status(session, tg_id: int, campaign: str, status: str, error: str | None = None) -> None:
    stmt = (
        update(CampaignSend)
        .where(CampaignSend.tg_id == tg_id, CampaignSend.campaign == campaign)
        .values(status=status, error=error, last_attempt_at=func.now())
    )
    await session.execute(stmt)
    await session.commit()

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["me", "no_sub"], default="me")
    parser.add_argument("--me-id", type=int, default=000000)
    parser.add_argument("--campaign", type=str, default="survey_2025_12")

    parser.add_argument("--min-start-date",
                        type=str,
                        default=None,
                        help='Format "dd.mm.YYYY". Select users with start_date > this date.',)
    
    parser.add_argument("--max-start-date",
                        type=str,
                        default=None,
                        help='Format "dd.mm.YYYY". Select users with start_date < this date (strict).',)
    
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--sleep", type=float, default=0.05, help="Pause between messages (seconds)")

    parser.add_argument("--pending-ttl-hours", type=int, default=2)

    parser.add_argument("--preview",
                        action="store_true",
                        help="Preview only: do not send messages and do not write to DB. Prints how many users would be targeted.")


    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

    bot = Bot(token=settings.tg_token)

    try:
        min_date = None
        if args.min_start_date:
            min_date = datetime.strptime(args.min_start_date, "%d.%m.%Y").date()
        
        max_date = None
        if args.max_start_date:
            max_date = datetime.strptime(args.max_start_date, "%d.%m.%Y").date()

        sent = blocked = failed = skipped = filtered = 0

        async with async_session() as session:
            if args.mode == "me":
                candidates = [(args.me_id, None)]
            else:
                stmt = select(User.tg_id, User.start_date).where(User.subscription_end.is_(None))
                rows = (await session.execute(stmt)).all()
                candidates = [(int(tg_id), start_date) for tg_id, start_date in rows if tg_id is not None]

            logging.info("Candidates count (pre-filter): %s", len(candidates))

            if args.preview:
                would = 0
                sample: list[int] = []

                for tg_id, start_date_str in candidates:
                    if min_date and not start_date_after(start_date_str, min_date):
                        continue
                    if max_date and not start_date_before(start_date_str, max_date):
                        continue

                    if await would_send_without_writing(session, tg_id, args.campaign, args.pending_ttl_hours):
                        would += 1
                        if len(sample) < 20:
                            sample.append(tg_id)

                logging.info("PREVIEW: would_send=%s (showing up to 20 tg_id): %s", would, sample)
                return
            
            for tg_id, start_date_str in candidates:
                if min_date and not start_date_after(start_date_str, min_date):
                    filtered += 1
                    continue

                if max_date and not start_date_before(start_date_str, max_date):
                    filtered += 1
                    continue

                got_slot = await reserve_recipient(session, tg_id, args.campaign, pending_ttl_hours=args.pending_ttl_hours)
                if not got_slot:
                    skipped += 1
                    continue

                status, err, _ = await safe_telegram_call(lambda: bot.send_message(chat_id=tg_id, 
                                                                                   text=SURVEY_TXT, parse_mode="HTML", 
                                                                                   reply_markup=build_keyboard(), 
                                                                                   disable_web_page_preview=True,),
                                                          dry_run=args.dry_run)
                
                await set_status(session, tg_id, args.campaign, status=status, error=err)

                if status == "sent":
                    sent += 1
                elif status == "blocked":
                    blocked += 1
                else:
                    failed += 1

                await asyncio.sleep(args.sleep)

        logging.info(
            "Done. sent=%s blocked=%s failed=%s skipped(already had record)=%s filtered(by date)=%s",
            sent, blocked, failed, skipped, filtered
        )

    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
