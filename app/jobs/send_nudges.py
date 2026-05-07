import argparse
import asyncio
import logging
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
from typing import Optional

from aiogram import Bot
from sqlalchemy import select

from app.config.settings import settings
from app.bot.database.session import async_session
from app.bot.database.models import User, UserNudgeState

from app.jobs.send_config import DEFAULT_TZ, NUDGE_SCHEDULE
from app.jobs.common import safe_telegram_call

def parse_now(value: str, tz: str) -> datetime:
    z = ZoneInfo(tz)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=z)
        except ValueError:
            pass
    raise ValueError('Bad --now format. Use "YYYY-MM-DD HH:MM" or "YYYY-MM-DD HH:MM:SS".')


def compute_due_at(start_at: datetime, offset) -> datetime:
    return start_at + offset


def find_ideal_step(start_at: datetime, now: datetime) -> Optional[int]:
    ideal: Optional[int] = None
    for i, (offset, _msg) in enumerate(NUDGE_SCHEDULE):
        due_at = compute_due_at(start_at, offset)
        if due_at <= now:
            ideal = i
        else:
            break
    return ideal


def in_quiet_hours(now_local: datetime, quiet: Optional[str]) -> bool:
    if not quiet:
        return False
    
    a, b = quiet.split("-")
    start_h = int(a)
    end_h = int(b)
    h = now_local.hour
    
    if start_h > end_h:
        return (h >= start_h) or (h < end_h)
    return start_h <= h < end_h


async def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--tz", type=str, default=DEFAULT_TZ)
    parser.add_argument("--now", type=str, default=None, help='Override now: "YYYY-MM-DD HH:MM[:SS]" in --tz')

    parser.add_argument("--limit", type=int, default=200, help="Max users per run")
    parser.add_argument("--sleep", type=float, default=0.05, help="Sleep between sends (seconds)")
    parser.add_argument("--retry-minutes", type=int, default=60, help="If failed, next attempt after N minutes")

    parser.add_argument("--only-tg-id", type=int, default=None, help="Process only this tg_id (tests)")
    parser.add_argument("--preview", action="store_true", help="No send and NO DB writes; show decisions")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="No send, BUT DB state will be updated as if sent (use carefully)",
    )
    parser.add_argument("--test-step", type=int, default=None, help="Send step N text to --only-tg-id, without DB changes")

    parser.add_argument(
        "--quiet-hours",
        type=str,
        default=None,
        help='Example: "23-9" means do nothing from 23:00 to 09:00 in --tz',
    )
    parser.add_argument(
        "--max-per-day",
        type=int,
        default=1,
        help="Maximum messages per user per calendar day in --tz (default 1)",
    )

    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

    tz = args.tz
    now_local = parse_now(args.now, tz) if args.now else datetime.now(ZoneInfo(tz))

    if in_quiet_hours(now_local, args.quiet_hours):
        logging.info("Quiet hours (%s). Exit without doing anything.", args.quiet_hours)
        return

    bot = Bot(token=settings.tg_token)

    try:
        if args.test_step is not None:
            if args.only_tg_id is None:
                raise SystemExit("--test-step requires --only-tg-id")

            step = args.test_step
            if step < 0 or step >= len(NUDGE_SCHEDULE):
                raise SystemExit(f"--test-step out of range: 0..{len(NUDGE_SCHEDULE) - 1}")

            _offset, msg = NUDGE_SCHEDULE[step]
            status, err, _ = await safe_telegram_call(
                lambda: bot.send_message(chat_id=args.only_tg_id, text=msg),
                dry_run=args.dry_run,
            )
            logging.info("TEST STEP done. status=%s err=%s", status, err)
            return

        async with async_session() as session:
            stmt = (
                select(UserNudgeState, User.start_at)
                .join(User, User.tg_id == UserNudgeState.tg_id)
                .where(
                    User.subscription_end.is_(None),
                    UserNudgeState.status == "active",
                    UserNudgeState.next_send_at.is_not(None),
                    UserNudgeState.next_send_at <= now_local,
                )
                .order_by(UserNudgeState.next_send_at.asc())
                .limit(args.limit)
            )

            if args.only_tg_id is not None:
                stmt = stmt.where(UserNudgeState.tg_id == args.only_tg_id)

            rows = (await session.execute(stmt)).all()
            logging.info("Due states: %s (now=%s tz=%s)", len(rows), now_local.isoformat(), tz)

            sent = blocked = failed = done = skipped = 0

            for state, start_at in rows:
                if start_at is None:
                    if not args.preview:
                        state.status = "done"
                        state.next_send_at = None
                        await session.commit()
                    done += 1
                    continue

                if args.max_per_day <= 1 and state.last_sent_at is not None:
                    last_day = state.last_sent_at.astimezone(ZoneInfo(tz)).date()
                    if last_day == now_local.date():
                        skipped += 1
                        continue

                current_step = int(state.step or 0)

                if current_step >= len(NUDGE_SCHEDULE):
                    if not args.preview:
                        state.status = "done"
                        state.next_send_at = None
                        await session.commit()
                    done += 1
                    continue

                ideal_step = find_ideal_step(start_at, now_local)

                if ideal_step is None:
                    skipped += 1
                    continue

                if current_step > ideal_step:
                    skipped += 1
                    continue

                send_step = ideal_step
                offset, msg = NUDGE_SCHEDULE[send_step]
                due_at = compute_due_at(start_at, offset)

                if args.preview:
                    logging.info(
                        "PREVIEW tg_id=%s start_at=%s current_step=%s ideal_step=%s send_step=%s due_at=%s last_sent_at=%s",
                        state.tg_id, start_at, current_step, ideal_step, send_step, due_at, state.last_sent_at
                    )
                    continue

                state.step = send_step
                state.next_send_at = due_at
                state.last_attempt_at = now_local
                await session.commit()

                status, err, _ = await safe_telegram_call(
                    lambda: bot.send_message(chat_id=state.tg_id, text=msg),
                    dry_run=args.dry_run,
                )

                if status == "sent":
                    state.last_sent_at = now_local
                    state.error = None

                    next_step = send_step + 1
                    state.step = next_step

                    if next_step >= len(NUDGE_SCHEDULE):
                        state.status = "done"
                        state.next_send_at = None
                        done += 1
                    else:
                        next_offset, _ = NUDGE_SCHEDULE[next_step]
                        state.next_send_at = compute_due_at(start_at, next_offset)

                    await session.commit()
                    sent += 1

                elif status == "blocked":
                    state.status = "blocked"
                    state.error = err
                    state.next_send_at = None
                    await session.commit()
                    blocked += 1

                else: # failed
                    state.error = err
                    state.next_send_at = now_local + timedelta(minutes=args.retry_minutes)
                    await session.commit()
                    failed += 1

                await asyncio.sleep(args.sleep)

            if args.preview:
                logging.info("PREVIEW done.")
            else:
                logging.info("Done nudges. sent=%s blocked=%s failed=%s done=%s skipped=%s", sent, blocked, failed, done, skipped)

    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
