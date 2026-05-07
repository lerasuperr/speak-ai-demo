from sqlalchemy.ext.asyncio import AsyncSession
from typing import Sequence, Type
from sqlalchemy import delete
from app.bot.database.models import Base

class BaseRepo:
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def purge_by_chat(self, 
                            model: Type[Base], 
                            chat_id: int) -> int:
        res = await self.session.execute(delete(model)
                                         .where(model.chat_id == chat_id))
        return max(res.rowcount or 0, 0)

    async def purge_chat_data(self, 
                              chat_id: int, 
                              models: Sequence[Type[Base]]) -> dict[str, int]:
        stats: dict[str, int] = {}
        
        for m in models:
            cnt = await self.purge_by_chat(m, chat_id)
            stats[m.__tablename__] = cnt

        return stats