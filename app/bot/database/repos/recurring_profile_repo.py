from datetime import date
from sqlalchemy import select, func, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.bot.database.models import RecurringProfile

class RecurringProfileRepo:
    def __init__(self, session):
        self.session = session

    async def upsert_recurring_profile(self,
                                       tg_id: int,
                                       payment_method_id: str,
                                       payment_method_type: str | None,
                                       plan: str,
                                       current_period_end, 
                                       status: str = "active") -> None:
        stmt = (
            pg_insert(RecurringProfile)
            .values(
                tg_id=tg_id,
                payment_method_id=payment_method_id,
                payment_method_type=payment_method_type,
                plan=plan,
                status=status,
                current_period_end=current_period_end,
            )
            .on_conflict_do_update(
                index_elements=["tg_id"],
                set_={
                    "payment_method_id": payment_method_id,
                    "payment_method_type": payment_method_type,
                    "plan": plan,
                    "status": status,
                    "current_period_end": current_period_end,
                    "updated_at": func.now(),
                    "blocked_at": None if status != "blocked" else func.now(),
                },
            )
        )
        await self.session.execute(stmt)
        await self.session.commit()

    async def has_active(self, tg_id: int) -> bool:
        stmt = (
            select(RecurringProfile.tg_id)
            .where(
                RecurringProfile.tg_id == tg_id,
                RecurringProfile.status == "active",
            )
            .limit(1)
        )
        row = (await self.session.execute(stmt)).first()
        return row is not None
    
    async def has_any(self, tg_id: int) -> bool:
        stmt = (
            select(RecurringProfile.tg_id)
            .where(RecurringProfile.tg_id == tg_id)
            .limit(1)
        )
        row = (await self.session.execute(stmt)).first()
        return row is not None
    
    async def block(self, tg_id: int) -> bool:
        stmt = (
            update(RecurringProfile)
            .where(
                RecurringProfile.tg_id == tg_id,
                RecurringProfile.status != "blocked",
            )
            .values(
                status="blocked",
                blocked_at=func.now(),
                updated_at=func.now(),
            )
        )
        res = await self.session.execute(stmt)
        await self.session.commit()
        return (res.rowcount or 0) > 0
    
    async def add_tokens_used_in_period(self,
                                        tg_id: int,
                                        total_tokens: int,
                                        today: date | None = None) -> bool:

        if not total_tokens or total_tokens <= 0:
            return False

        if today is None:
            today = date.today()

        stmt = (
            update(RecurringProfile)
            .where(
                RecurringProfile.tg_id == tg_id,
                RecurringProfile.current_period_end >= today,
            )
            .values(
                tokens_used_in_period=RecurringProfile.tokens_used_in_period + total_tokens,
                updated_at=func.now(),
            )
        )
        res = await self.session.execute(stmt)
        await self.session.commit()
        return (res.rowcount or 0) > 0

    async def reset_tokens_used_in_period(self, tg_id: int) -> None:
        stmt = (
            update(RecurringProfile)
            .where(RecurringProfile.tg_id == tg_id)
            .values(tokens_used_in_period=0, updated_at=func.now())
        )
        await self.session.execute(stmt)
        await self.session.commit()
