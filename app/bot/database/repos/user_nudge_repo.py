from datetime import datetime, timedelta
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.bot.database.models import UserNudgeState

FIRST_DELAY = timedelta(hours=2)

class UserNudgeRepo:
    def __init__(self, session):
        self.session = session

    async def ensure_state(self, tg_id: int, start_at: datetime) -> None:
        next_send_at = start_at + FIRST_DELAY

        stmt = (
            pg_insert(UserNudgeState)
            .values(
                tg_id=tg_id,
                step=0,
                next_send_at=next_send_at,
                status="active",
            )
            .on_conflict_do_nothing(index_elements=["tg_id"])
        )
        await self.session.execute(stmt)
