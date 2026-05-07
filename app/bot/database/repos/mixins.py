from typing import Optional, Type, TypeVar, List
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.database.models import Base 

T = TypeVar("T", bound=Base)

class ChatListMixin:
    model: Type[T]
    default_order_col: str = "id"

    async def list_for_chat(self,
                            chat_id: int,
                            order_by: Optional[str] = None,
                            descending: bool = True,
                            limit: Optional[int] = None) -> List[T]:
        m = self.model
        order_col_name = order_by or self.default_order_col
        order_col = getattr(m, order_col_name)

        stmt = (
            select(m)
            .where(m.chat_id == chat_id)
            .order_by(order_col.desc() if descending else order_col.asc())
        )

        if limit is not None:
            stmt = stmt.limit(limit)

        res = await self.session.execute(stmt)
        return list(res.scalars().all())

class ChatPruneMixin(ChatListMixin):
    prune_key_col: str = "id"

    async def keep_only_last_n(self, 
                               chat_id: int, 
                               keep: int = 5) -> int:
        if keep < 0:
            return await self.purge_chat_data(chat_id, models=(self.model,))

        last_rows = await self.list_for_chat(chat_id, 
                                             order_by=self.prune_key_col, 
                                             descending=True, 
                                             limit=keep)
        last_keys = [getattr(obj, self.prune_key_col) for obj in last_rows]

        if not last_keys:
            return await self.purge_chat_data(chat_id, models=(self.model,))

        key_col = getattr(self.model, self.prune_key_col)
        res = await self.session.execute(
            delete(self.model).where(
                self.model.chat_id == chat_id,
                ~key_col.in_(last_keys)
            )
        )
        return res.rowcount or 0

