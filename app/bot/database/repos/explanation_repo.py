from sqlalchemy import select
from typing import Optional

from .base import BaseRepo
from .mixins import ChatPruneMixin

from app.bot.database.models import Explanation

class ExplanationRepo(BaseRepo, ChatPruneMixin):
    model = Explanation
    default_order_col = "id"
    prune_key_col = "id"
    
    async def create(self, chat_id: int, message_id: int, original: str, second: str) -> Explanation:
        obj = Explanation(chat_id=chat_id, 
                          message_id=message_id, 
                          original=original, 
                          second=second)
        self.session.add(obj)
        return obj

    async def fetch_by_msg(self, chat_id: int, message_id: int) -> Optional[Explanation]:
        return await self.session.scalar(
            select(Explanation).where(Explanation.chat_id == chat_id, 
                                      Explanation.message_id == message_id)
        )
