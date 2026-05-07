from datetime import date, datetime
from zoneinfo import ZoneInfo
from sqlalchemy import select, update
from typing import Literal, Optional

from .base import BaseRepo
from app.bot.database.models import User
from app.bot.database.default import *

class UserRepo(BaseRepo):
    async def fetch_by_tg_id(self, tg_id: int) -> Optional[User]:
        return await self.session.scalar(select(User).where(User.tg_id == tg_id))

    async def create_defaults(self, tg_id: int, start_date: str) -> User:
        user = User(tg_id=tg_id, 
                    level=DEFAULT_LEVEL, 
                    speed=DEFAULT_SPEED, 
                    voice=DEFAULT_VOICE,
                    current_topic=DEFAULT_TOPIC,
                    limit=DEFAULT_LIMIT,
                    start_date=start_date,
                    start_at=datetime.now(ZoneInfo("Europe/Moscow")),
                    subscription_end=DEFAULT_SUBSCRIPTION,
                    subscription_plan=DEFAULT_PLAN)
        self.session.add(user)
        return user
    
    async def reset_defaults(self, tg_id: int) -> Optional[User]:
        await self.session.execute(
            update(User)
            .where(User.tg_id == tg_id)
            .values(level=DEFAULT_LEVEL, 
                    speed=DEFAULT_SPEED, 
                    voice=DEFAULT_VOICE,
                    current_topic=DEFAULT_TOPIC, 
                    start=True))
        return await self.fetch_by_tg_id(tg_id)
    
    async def set_option(self, 
                         tg_id: int, 
                         field: Literal["level", "speed", "voice", "current_topic"], 
                         value: str | None,
                         *,
                         allow_none: bool = False) -> bool:
        
        allowed = ALLOWED_FIELDS.get(field)

        if value is None:
            if not allow_none:
                return False 
        else:
            if not allowed or value not in allowed:
                return False
        
        user: Optional[User] = await self.session.scalar(select(User).where(User.tg_id == tg_id))
        
        if not user:
            return False
        
        if getattr(user, field) == value:
            return True
        
        col = getattr(User, field)
        res = await self.session.execute(update(User)
                                         .where(User.tg_id == tg_id)
                                         .values({col: value}))

        setattr(user, field, value)

        return bool(res.rowcount and res.rowcount > 0)
    
    async def set_start(self, *, tg_id: int, value: bool) -> bool:
        res = await self.session.execute(update(User)
                                         .where(User.tg_id == tg_id)
                                         .values(start=value)
        )
        return bool(res.rowcount)

    async def update_subscription(self, tg_id: int, value: date | None, plan: str | None = None) -> bool:
        res = await self.session.execute(update(User)
                                         .where(User.tg_id == tg_id)
                                         .values(subscription_end=value,
                                                 subscription_plan=plan))
        return bool(res.rowcount)
    
    async def update_limit(self, tg_id: int, limit: int) -> bool:
        res = await self.session.execute(update(User)
                                         .where(User.tg_id == tg_id)
                                         .values(limit=limit-1))
        return bool(res.rowcount)

