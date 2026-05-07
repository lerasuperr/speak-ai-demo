import argparse
import asyncio
import logging
from datetime import datetime, date, timedelta, timezone
from typing import Optional, Tuple

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.config.settings import settings
from app.bot.database.session import async_session
from app.bot.database.models import User, CampaignSend
from app.jobs.common import safe_telegram_call
from app.jobs.send_config import DISCOUNT_TXT


DATE_FMT = "%d.%m.%Y"


def parse_dmy(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    return datetime.strptime(s, DATE_FMT).date()


def start_date_after(start_date_str: Optional[str], min_d: date) -> bool:
    d = parse_dmy(start_date_str)
    return d is not None and d > min_d


def start_date_before(start_date_str: Optional[str], max_d: date) -> bool:
    d = parse_dmy(start_date_str)
    return d is not None and d < max_d


def kb_discount_year() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✨ Открыть безлимитный доступ", callback_data="plan:year")]
    ])

async def reserve_recipient(session,
                            tg_id: int,
                            campaign: str,
                            pending_ttl_hours: int) -> bool:

    now = datetime.now(timezone.utc)

    ttl = timedelta(hours=pending_ttl_hours)

    stmt = select(CampaignSend).where(
        CampaignSend.tg_id == tg_id,
        CampaignSend.campaign == campaign,
    )
    row = (await session.execute(stmt)).scalars().first()

    if row is None:
        ins = pg_insert(CampaignSend).values(
            tg_id=tg_id,
            campaign=campaign,
            status="pending",
            error=None,
            last_attempt_at=now,
        )
        ins = ins.on_conflict_do_nothing(index_elements=["tg_id", "campaign"])
        await session.execute(ins)
        await session.commit()
        return True

    if row.status in ("sent", "blocked"):
        return False

    if row.status == "pending" and row.last_attempt_at is not None:
        if (now - row.last_attempt_at) < ttl:
            return False

    row.status = "pending"
    row.error = None
    row.last_attempt_at = now
    await session.commit()
    return True


async def set_status(session,
                     tg_id: int,
                     campaign: str,
                     status: str,
                     error: Optional[str]) -> None:
    stmt = select(CampaignSend).where(
        CampaignSend.tg_id == tg_id,
        CampaignSend.campaign == campaign,
    )
    row = (await session.execute(stmt)).scalars().first()

    if row is None:
        now = datetime.now(timezone.utc)
        ins = pg_insert(CampaignSend).values(
            tg_id=tg_id,
            campaign=campaign,
            status=status,
            error=error,
            last_attempt_at=now,
        ).on_conflict_do_update(
            index_elements=["tg_id", "campaign"],
            set_={"status": status, "error": error, "last_attempt_at": now})
        await session.execute(ins)
        await session.commit()
        return

    row.status = status
    row.error = error
    row.last_attempt_at = datetime.now(timezone.utc)
    await session.commit()


async def would_send_without_writing(session,
                                     tg_id: int,
                                     campaign: str,
                                     pending_ttl_hours: int) -> bool:
    now = datetime.now(timezone.utc)
    ttl = timedelta(hours=pending_ttl_hours)

    stmt = select(CampaignSend.status, CampaignSend.last_attempt_at).where(
        CampaignSend.tg_id == tg_id,
        CampaignSend.campaign == campaign,
    )
    row = (await session.execute(stmt)).first()
    if row is None:
        return True

    status, last_attempt_at = row
    if status in ("sent", "blocked"):
        return False

    if status == "pending" and last_attempt_at is not None:
        if (now - last_attempt_at) < ttl:
            return False

    return True


async def safe_send_discount(bot: Bot, tg_id: int, *, dry_run: bool) -> tuple[str, Optional[str]]:
    status, err, _ = await safe_telegram_call(
        lambda: bot.send_message(
            chat_id=tg_id,
            text=DISCOUNT_TXT,
            parse_mode="html",
            disable_web_page_preview=True,
            reply_markup=kb_discount_year(),
        ),
        dry_run=dry_run,
    )
    return status, err


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["me", "no_sub"], default="no_sub")
    parser.add_argument("--me-id", type=int, default=0000000)
    
    parser.add_argument("--campaign", type=str, required=True)
    parser.add_argument("--pending-ttl-hours", type=int, default=2)

    parser.add_argument("--min-start-date", type=str, default=None, help='Format "dd.mm.YYYY" (strict >)')
    parser.add_argument("--max-start-date", type=str, default=None, help='Format "dd.mm.YYYY" (strict <)')

    parser.add_argument("--sleep", type=float, default=0.05)
    parser.add_argument("--limit", type=int, default=500)

    parser.add_argument("--dry-run", action="store_true", help="Do not send messages, but DB will be updated")
    parser.add_argument("--preview", action="store_true", help="Preview only: NO send and NO DB writes")

    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

    min_d = parse_dmy(args.min_start_date) if args.min_start_date else None
    max_d = parse_dmy(args.max_start_date) if args.max_start_date else None

    bot = Bot(token=settings.tg_token)

    sent = blocked = failed = skipped = filtered = 0

    try:
        async with async_session() as session:
            if args.mode == "me":
                candidates: list[Tuple[int, Optional[str]]] = [(args.me_id, None)]
            else:
                stmt = (
                    select(User.tg_id, User.start_date)
                    .where(User.subscription_end.is_(None))
                    .limit(args.limit)
                )
                rows = (await session.execute(stmt)).all()
                candidates = [(int(tg_id), start_date) for tg_id, start_date in rows if tg_id is not None]

            logging.info("Candidates count (pre-filter): %s", len(candidates))

            if args.preview:
                would = 0
                sample: list[int] = []
                for tg_id, start_date_str in candidates:
                    if min_d and not start_date_after(start_date_str, min_d):
                        continue
                    if max_d and not start_date_before(start_date_str, max_d):
                        continue

                    ok = await would_send_without_writing(session, tg_id, args.campaign, args.pending_ttl_hours)
                    if ok:
                        would += 1
                        if len(sample) < 20:
                            sample.append(tg_id)

                logging.info("PREVIEW: would_send=%s (up to 20 tg_id): %s", would, sample)
                return

            for tg_id, start_date_str in candidates:
                if min_d and not start_date_after(start_date_str, min_d):
                    filtered += 1
                    continue
                if max_d and not start_date_before(start_date_str, max_d):
                    filtered += 1
                    continue

                ok = await reserve_recipient(session, tg_id, args.campaign, args.pending_ttl_hours)
                if not ok:
                    skipped += 1
                    continue

                status, err = await safe_send_discount(bot, tg_id, dry_run=args.dry_run)

                if status == "sent":
                    await set_status(session, tg_id, args.campaign, status="sent", error=None)
                    sent += 1
                elif status == "blocked":
                    await set_status(session, tg_id, args.campaign, status="blocked", error=err)
                    blocked += 1
                else:
                    await set_status(session, tg_id, args.campaign, status="failed", error=err)
                    failed += 1

                await asyncio.sleep(args.sleep)

            logging.info(
                "Done. sent=%s blocked=%s failed=%s skipped(already had record/pending fresh)=%s filtered(by date)=%s",
                sent, blocked, failed, skipped, filtered
            )

    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
