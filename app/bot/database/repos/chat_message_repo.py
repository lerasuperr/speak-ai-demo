# db/repos/chat_message_repo.py
from .base import BaseRepo
from sqlalchemy import select, delete
from app.bot.database.models import ChatMessage
from typing import List, Optional

class ChatMessageRepo(BaseRepo):
    async def add(self, 
                  chat_id: int, 
                  user_text: str, 
                  assistant_text: str,
                  keep_last_pairs: int | None = 5,) -> ChatMessage:
        
        if not user_text or not user_text.strip():
            raise ValueError("user_text is empty")
        if not assistant_text or not assistant_text.strip():
            raise ValueError("assistant_text is empty")
        
        obj = ChatMessage(chat_id=chat_id, 
                          user=user_text.strip(), 
                          assistant=assistant_text.strip())
        
        self.session.add(obj)

        if keep_last_pairs is not None and keep_last_pairs > 0:
            await self.prune_old_pairs(chat_id, keep_last_pairs)
        
        return obj

    async def last_pairs(self, 
                        chat_id: int,
                        keep: int) -> List[ChatMessage]:
        stmt = (
            select(ChatMessage)
            .where(ChatMessage.chat_id == chat_id)
            .order_by(ChatMessage.id.desc())
            .limit(keep)
        )
        rows = list((await self.session.execute(stmt)).scalars().all())
        rows.reverse()
        return rows

    async def prune_old_pairs(self, 
                              chat_id: int, 
                              keep: int) -> int:
        threshold_stmt = (
            select(ChatMessage.id)
            .where(ChatMessage.chat_id == chat_id)
            .order_by(ChatMessage.id.desc())
            .offset(keep - 1)
            .limit(1)
        )

        threshold_id = (await self.session.execute(threshold_stmt)).scalar_one_or_none()

        if threshold_id is None:
            return 0
        
        res = await self.session.execute(
            delete(ChatMessage)
            .where(ChatMessage.chat_id == chat_id, 
                   ChatMessage.id < threshold_id)
        )
        
        return res.rowcount or 0
    
    async def last_assistant_text(self, chat_id: int) -> Optional[str]:
        stmt = (
            select(ChatMessage.assistant)
            .where(ChatMessage.chat_id == chat_id, ChatMessage.assistant.is_not(None))
            .order_by(ChatMessage.id.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()
