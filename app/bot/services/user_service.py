from dataclasses import dataclass
from datetime import date
import time, asyncio
from typing import Optional, Tuple, Dict
from app.bot.database.models import User
from app.bot.database.repos.user_nudge_repo import UserNudgeRepo
from app.bot.database.repos.user_repo import UserRepo
from app.bot.database.default import ALLOWED_FIELDS
from app.bot.utils.date import calc_end_from_start, parse_dmy, today_str

@dataclass
class UserProfile:
    tg_id: int
    level: str
    speed: str
    voice: str
    current_topic: str | None
    start: bool
    limit: int
    start_date: str | None
    subscription_end: date | None 
    subscription_plan: str | None
    cached_at: float

class UserService:
    def __init__(self, session, ttl_seconds: int = 300):
        self.session = session
        self.ttl = ttl_seconds
        self._cache: Dict[int, Tuple[float, UserProfile]] = {}
        self._locks: Dict[int, asyncio.Lock] = {}

    def _lock(self, uid: int) -> asyncio.Lock:
        return self._locks.setdefault(uid, asyncio.Lock())

    def _is_fresh(self, ts: float) -> bool:
        return (time.time() - ts) < self.ttl
    
    async def _to_profile(self, row: User) -> UserProfile:

        return UserProfile(
            tg_id=row.tg_id, 
            level=row.level, 
            speed=row.speed,
            voice=row.voice,
            current_topic=row.current_topic,
            start=bool(row.start),
            limit=row.limit,
            start_date=row.start_date,
            subscription_end=row.subscription_end,
            subscription_plan=row.subscription_plan,
            cached_at=time.time()
        )

    async def user_exists(self, tg_id: int) -> bool:    
        if tg_id in self._cache:
            ts, _ = self._cache[tg_id]
            if self._is_fresh(ts):
                return True
        return (await UserRepo(self.session).fetch_by_tg_id(tg_id)) is not None
    
    async def ensure_user(self, tg_id: int) -> UserProfile:
        if tg_id in self._cache:
            ts, prof = self._cache[tg_id]
            if self._is_fresh(ts):
                return prof

        async with self._lock(tg_id):
            if tg_id in self._cache:
                ts, prof = self._cache[tg_id]
                if self._is_fresh(ts):
                    return prof

            repo = UserRepo(self.session)
            row = await repo.fetch_by_tg_id(tg_id)
            if row is None:
                row = await repo.create_defaults(tg_id, today_str())

                nudge_repo = UserNudgeRepo(self.session)
                await nudge_repo.ensure_state(tg_id=row.tg_id, start_at=row.start_at)

                await self.session.commit()

            prof = await self._to_profile(row)
            self._cache[tg_id] = (time.time(), prof)
            return prof
        
    async def reset_user_defaults(self, tg_id: int) -> Optional[UserProfile]:
        repo = UserRepo(self.session)
        row = await repo.fetch_by_tg_id(tg_id)

        if row is None:
            return None
        
        row = await repo.reset_defaults(tg_id)
        await self.session.commit()
        prof = await self._to_profile(row)
        self._cache[tg_id] = (time.time(), prof)

        return prof
    
    async def set_user_option(self, 
                              tg_id: int, 
                              field: str, 
                              value: str | None) -> Optional[UserProfile]:
        
        if field not in ALLOWED_FIELDS:
            return False

        if value is not None:
            allowed = ALLOWED_FIELDS.get(field)
            if not allowed or value not in allowed:
                return False
        
        repo = UserRepo(self.session)
        changed = await repo.set_option(tg_id, field, value, allow_none=(value is None))
        await self.session.commit()

        if not changed:
            return None
        
        row = await repo.fetch_by_tg_id(tg_id)
        prof = await self._to_profile(row)
        self._cache[tg_id] = (time.time(), prof)

        return prof
    
    async def set_start(self, tg_id: int, value: bool) -> Optional[UserProfile]:
        ok = await UserRepo(self.session).set_start(tg_id=tg_id, value=value)

        if not ok:
            return None
        
        await self.session.commit()

        row = await UserRepo(self.session).fetch_by_tg_id(tg_id)
        prof = await self._to_profile(row)

        self._cache[tg_id] = (time.time(), prof)

        return prof

    async def update_subscription(self, 
                                  tg_id: int, 
                                  value: str | None = None, 
                                  plan: str | None = None) -> Optional[UserProfile]:

        if isinstance(value, str):
            value = parse_dmy(value)
        elif value is not None and not isinstance(value, date):
            raise TypeError("subscription must be date | None | 'dd.mm.yyyy'")
        
        if value is None and plan is None:
            end_date = None
            current_plan = None
        else:
            if value is None:
                raise ValueError("date of purchase is required when plan is provided")
            if plan not in ("month", "year"):
                raise ValueError("plan must be 'month' or 'year'")
            end_date = calc_end_from_start(value, plan)
            current_plan = plan

        repo = UserRepo(self.session)
        await repo.update_subscription(tg_id, end_date, current_plan)
        await self.session.commit()

        self._cache.pop(tg_id, None)
        row = await UserRepo(self.session).fetch_by_tg_id(tg_id)
        
        if not row:
            raise RuntimeError("User not found after update")
        
        return await self._to_profile(row)

    async def update_limit(self, tg_id: int, limit: int) -> None:
        repo = UserRepo(self.session)
        await repo.update_limit(tg_id, limit)
        await self.session.commit()
        self._cache.pop(tg_id, None) 