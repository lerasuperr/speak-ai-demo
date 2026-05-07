from aiogram import Bot
from aiogram.types import Message, CallbackQuery
from typing import Dict

from app.bot.database.session import async_session
from app.bot.database.repos.explanation_repo import ExplanationRepo
from app.bot.database.repos.translation_repo import TranslationRepo
from app.bot.helpers.const import BLOCKED
from app.bot.keyboards.keyboards import kb
from app.bot.utils.errors import log_exception
from app.bot.utils.except_delete_m import safe_delete

async def pac_translation(bot: Bot, 
                          chat_id: int, 
                          keep: int = 5,
                          session_factory=async_session) -> None:
    async with session_factory() as session:
        repo = TranslationRepo(session)
        before = await repo.list_for_chat(chat_id, order_by="message_id")

        before_map: Dict[int, int | None] = {
            r.message_id: (r.reply_message_id or None) for r in before
        }

        await repo.keep_only_last_n(chat_id, keep)
        await session.commit()

        after = await repo.list_for_chat(chat_id, order_by="message_id")
        kept = {r.message_id for r in after}
        
        removed_ids = [mid for mid in before_map.keys() if mid not in kept]

    for voice_mid in removed_ids:
        try:
            await bot.edit_message_reply_markup(chat_id=chat_id, message_id=voice_mid, reply_markup=None)
        except Exception:
            pass
        rid = before_map.get(voice_mid)
        if rid:
            try:
                await bot.delete_message(chat_id=chat_id, message_id=rid)
            except Exception:
                pass

async def pac_explanations(bot: Bot, 
                           chat_id: int, 
                           keep: int = 5,
                           session_factory=async_session) -> None:
    async with session_factory() as session:
        repo = ExplanationRepo(session)
        rows = await repo.list_for_chat(chat_id, order_by="id")

        norm_keep = 0 if keep < 0 else keep
        targets = rows[norm_keep:] 
        
        for r in targets:
            for target_mid in (r.message_id, r.message_id + 1):
                try:
                    await bot.edit_message_text(chat_id=chat_id,
                                                message_id=target_mid,
                                                text=r.original, parse_mode="html",
                                                reply_markup=None)
                except Exception:
                    try:
                        await bot.edit_message_reply_markup(chat_id=chat_id,
                                                            message_id=target_mid,
                                                            reply_markup=None)
                    except Exception:
                        pass
        
        await repo.keep_only_last_n(chat_id, keep=keep)
        await session.commit()

async def has_explanation(text: str | None) -> bool:
    s = (text or '').strip().casefold()
    return s not in BLOCKED

async def housekeeping(bot: Bot,
                       chat_id: int,
                       message_id: int,  
                       first_message: str, 
                       second_message: str,
                       session_factory,
                       keep: int = 5) -> None:
    try:
        async with session_factory() as session:
            explanation_repo = ExplanationRepo(session)

            if await has_explanation(second_message):
                await explanation_repo.create(chat_id=chat_id, 
                                              message_id=message_id, 
                                              original=first_message, 
                                              second=second_message)
                await session.commit()

        await pac_explanations(bot, chat_id, keep, session_factory=session_factory)

    except Exception as e:
        await log_exception(e, message_id, chat_id, note="housekeeping")

async def register_and_attach_kb(sent: Message, 
                                 original_text: str,
                                 session_factory=async_session):
    message_id = sent.message_id
    chat_id = sent.chat.id

    try:
        async with session_factory() as session:
            repo = TranslationRepo(session)
            await repo.upsert(chat_id=chat_id, 
                              message_id=message_id, 
                              original=original_text)
            await session.commit()
    except Exception as e:
        await log_exception(e, message_id, chat_id, "set_translation (ошибка при сохранении в БД)")
        return

    try:
        await sent.edit_reply_markup(reply_markup=await kb.for_voice(message_id))
    except Exception as e:
        await log_exception(e, message_id, chat_id, "edit_reply_markup (не удалось добавить кнопки)")

    try:
        await pac_translation(sent.bot, chat_id, 5, session_factory)
    except Exception as e:
         await log_exception(e, message_id, chat_id, "pac_translation (не удалось прибрать старые кнопки)")

async def delete_this_and_prev(callback: CallbackQuery, count: int = 2) -> None:
    chat_id = callback.message.chat.id
    base_id = callback.message.message_id
    for i in range(count):
        await safe_delete(callback.bot, chat_id, base_id - i)