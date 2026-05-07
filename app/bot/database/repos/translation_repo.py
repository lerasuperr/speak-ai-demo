from sqlalchemy import select, delete
from typing import Optional

from .base import BaseRepo
from .mixins import ChatPruneMixin

from app.bot.database.models import Translation

class TranslationRepo(BaseRepo, ChatPruneMixin):
    model = Translation
    default_order_col = "message_id"
    prune_key_col = "message_id"

    async def upsert(self, 
                     chat_id: int, 
                     message_id: int,
                     reply_message_id: int | None = None,
                     original: str | None = None,
                     translated: str | None = None,
                     overwrite_original: bool = False, ) -> Translation:

        obj = await self.session.scalar(
            select(Translation).where(Translation.chat_id == chat_id, 
                                      Translation.message_id == message_id)
        )
        if obj:
            changed = False
            if translated is not None and obj.translation_text != translated:
                obj.translation_text = translated
                changed = True
            if reply_message_id is not None and obj.reply_message_id != reply_message_id:
                obj.reply_message_id = reply_message_id
                changed = True
            if overwrite_original and original is not None and original and obj.original != original:
                obj.original = original
                changed = True

            if changed:
                self.session.add(obj)
            return obj
        
        obj = Translation(chat_id=chat_id, 
                          message_id=message_id,
                          reply_message_id=reply_message_id, 
                          original=original,
                          translation_text=translated)
        self.session.add(obj)

        return obj

    async def fetch_by_msg(self, chat_id: int, message_id: int) -> Optional[Translation]:
        return await self.session.scalar(
            select(Translation).where(Translation.chat_id == chat_id, Translation.message_id == message_id)
        )

 
