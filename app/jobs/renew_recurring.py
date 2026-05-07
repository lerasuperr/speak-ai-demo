import argparse
import asyncio
import hashlib
import logging
import time
import uuid
from datetime import date

from sqlalchemy import select

from app.bot.database.session import async_session
from app.bot.database.models import RecurringProfile, User
from app.bot.services.user_service import UserService
from app.bot.utils.date import today_str
from app.bot.utils.payment_yookassa import create_recurring_payment, check_payment
from app.bot.helpers.mini_answers import plan_amount
from app.bot.utils.sheets.paid_users_sheet import append_payment_row

POLL_SECONDS = 60
POLL_INTERVAL = 3

TEST_RENEWAL_OVERRIDES = {
    12345678: "10.00", 
}

def make_idempotence_key(tg_id: int, period_end: date, today: date) -> str:
    raw = f"renew:{tg_id}:{period_end.isoformat()}:{today.isoformat()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


async def poll_payment_status(payment_id: str) -> str | None:
    start = time.monotonic()
    deadline = start + POLL_SECONDS

    while True:
        try:
            p = await check_payment(payment_id)
            status = getattr(p, "status", None)
            if status in ("succeeded", "canceled"):
                return status
        except Exception:
            pass

        if time.monotonic() >= deadline:
            return None

        await asyncio.sleep(POLL_INTERVAL)

async def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--mode", choices=["all", "me"], default="all")

    parser.add_argument("--me-id", type=int, default=000000)

    parser.add_argument("--preview", action="store_true",
                        help="Только показать кандидатов, без платежей и без записей.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Симуляция: не создавать платежи и не писать изменения в БД.")
    parser.add_argument("--force", action="store_true",
                        help="Принудительно пытаться списать даже если период еще не закончился (для тестов).")
    parser.add_argument("--new-idem", action="store_true",
                        help="Сгенерировать новый idempotence key (для ручного ретрая в тот же день).")
    parser.add_argument("--limit", type=int, default=0,
                        help="Ограничить число обработанных пользователей (0 = без лимита).")
    parser.add_argument("--test-amount", type=str, default=None,
                        help="Переопределить сумму (например 10). Разрешено только при --mode me.")
    parser.add_argument("--no-extend", action="store_true",
                        help="При succeeded НЕ продлевать подписку и НЕ менять current_period_end (безопасный тест).")

    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    log = logging.getLogger("renew_recurring")

    today = date.today()

    if args.test_amount is not None and args.mode != "me":
        raise SystemExit("--test-amount разрешен только при --mode me")

    async with async_session() as session:
        user_service = UserService(session, ttl_seconds=300)

        stmt = (
            select(RecurringProfile)
            .where(RecurringProfile.status.in_(["active", "failed"]))
            .with_for_update(skip_locked=True)
        )

        if args.mode == "me":
            stmt = stmt.where(RecurringProfile.tg_id == args.me_id)

        rows = (await session.execute(stmt)).scalars().all()
        log.info("Profiles fetched: %s", len(rows))

        candidates: list[RecurringProfile] = []
        for rp in rows:
            if not rp.current_period_end:
                continue
            if args.force or (rp.current_period_end <= today):
                candidates.append(rp)

        if args.limit and args.limit > 0:
            candidates = candidates[:args.limit]

        log.info("Candidates today=%s force=%s: %s", today.isoformat(), args.force, len(candidates))

        if args.preview:
            log.info("PREVIEW tg_ids (up to 20): %s", [p.tg_id for p in candidates[:20]])
            return

        processed = succeeded = failed = skipped = 0

        for rp in candidates:
            processed += 1

            if not rp.payment_method_id:
                skipped += 1
                log.info("Skip tg_id=%s: no payment_method_id", rp.tg_id)
                continue

            if rp.tg_id in TEST_RENEWAL_OVERRIDES:
                amount = TEST_RENEWAL_OVERRIDES[rp.tg_id]
                log.info("Using override amount for tg_id=%s amount=%s", rp.tg_id, amount)
            else:
                amount = plan_amount(rp.plan)

            base_idem = make_idempotence_key(rp.tg_id, rp.current_period_end, today)
            idem_key = base_idem if not args.new_idem else f"{base_idem}{uuid.uuid4().hex[:8]}"

            log.info(
                "Attempt renewal tg_id=%s plan=%s amount=%s period_end=%s status_before=%s idem=%s force=%s no_extend=%s",
                rp.tg_id, rp.plan, amount, rp.current_period_end, rp.status, idem_key, args.force, args.no_extend
            )

            if args.dry_run:
                continue

            try:
                payment = await create_recurring_payment(
                    tg_id=rp.tg_id,
                    amount=amount,
                    plan=rp.plan,
                    payment_method_id=rp.payment_method_id,
                    idempotence_key=idem_key,
                )

                payment_id = getattr(payment, "id", None)
                status = getattr(payment, "status", None)

                if not payment_id:
                    raise RuntimeError("No payment.id returned by YooKassa")

                if status not in ("succeeded", "canceled"):
                    polled = await poll_payment_status(payment_id)
                    if polled is not None:
                        status = polled

                if status == "succeeded":
                    rp.last_payment_id = payment_id
                    rp.last_fail_reason = None
                    rp.status = "active"

                    if not args.no_extend:
                        purchase_date = today
                        if rp.current_period_end and rp.current_period_end > today:
                            purchase_date = rp.current_period_end

                        fresh = await user_service.update_subscription(rp.tg_id, purchase_date, rp.plan)

                        rp.current_period_end = fresh.subscription_end
                        rp.tokens_used_in_period = 0  

                    await session.commit()
                    succeeded += 1

                    try:
                        row = (
                            await session.execute(
                                select(User.start_date).where(User.tg_id == rp.tg_id).limit(1)
                            )
                        ).first()
                        start_date_str = (row[0] if row and row[0] else "") 

                        await append_payment_row(user_id=rp.tg_id,
                                                username=None,              
                                                start_date=start_date_str, 
                                                subscription_date=today_str(),
                                                purchase_amount=amount,      
                                                payment_method="autopay")
                        log.info("GoogleSheet appended tg_id=%s amount=%s method=autopay", rp.tg_id, amount)
                    except Exception:
                        log.exception("Failed to append autopay row to Google Sheet tg_id=%s", rp.tg_id)

                    log.info("Renewal succeeded tg_id=%s payment_id=%s new_end=%s",
                             rp.tg_id, payment_id, rp.current_period_end)

                else:
                    rp.status = "failed"
                    rp.last_payment_id = payment_id
                    rp.last_fail_reason = f"yk_status={status}"
                    await session.commit()
                    failed += 1
                    log.warning("Renewal failed tg_id=%s payment_id=%s status=%s",
                                rp.tg_id, payment_id, status)

            except Exception as e:
                rp.status = "failed"
                rp.last_fail_reason = str(e)
                await session.commit()
                failed += 1
                log.exception("Renewal exception tg_id=%s: %s", rp.tg_id, e)

        log.info("Done. processed=%s succeeded=%s failed=%s skipped=%s",
                 processed, succeeded, failed, skipped)

if __name__ == "__main__":
    asyncio.run(main())
