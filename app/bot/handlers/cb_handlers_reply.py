from aiogram import Router, F
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession
from app.bot.database.repos.translation_repo import TranslationRepo
from app.bot.keyboards.keyboards import kb
from app.bot.services.translate import translate_text
from app.bot.utils.dedupe_guard import release_voice, try_acquire_voice

router_cb_reply = Router()

async def _try_remove_inline_keyboard(bot, chat_id: int, message_id: int):
    try:
        await bot.edit_message_reply_markup(chat_id=chat_id, message_id=message_id, reply_markup=None)
    except Exception:
        pass

@router_cb_reply.callback_query(F.data.startswith("show_text:"))
async def cb_show_text(callback: CallbackQuery,
                       translation_repo: TranslationRepo,
                       session: AsyncSession):
    await callback.answer()

    voice_id   = int(callback.data.split(":")[1])
    chat_id    = callback.message.chat.id
    clicked_id = callback.message.message_id

    rec = await translation_repo.fetch_by_msg(chat_id, voice_id)
    if not rec or not rec.original:
        await callback.message.reply("Оригинал не найден.", show_alert=False)
        return

    if rec.reply_message_id and clicked_id not in (voice_id, rec.reply_message_id):
        await _try_remove_inline_keyboard(callback.bot, chat_id, clicked_id)
        return

    if not await try_acquire_voice(chat_id, voice_id):
        return

    try:
        await _try_remove_inline_keyboard(callback.bot, chat_id, clicked_id)
        await _try_remove_inline_keyboard(callback.bot, chat_id, voice_id)

        rec = await translation_repo.fetch_by_msg(chat_id, voice_id)

        if rec.reply_message_id:
            try:
                await callback.bot.edit_message_text(chat_id=chat_id,
                                                     message_id=rec.reply_message_id,
                                                     text=rec.original,
                                                     reply_markup=await kb.for_text(original_shown=True, 
                                                                                    voice_msg_id=voice_id))
            except Exception:
                await translation_repo.upsert(chat_id, voice_id, reply_message_id=None)
                await session.commit()
            else:
                return

        sent = await callback.bot.send_message(chat_id=chat_id,
                                               text=rec.original,
                                               reply_to_message_id=voice_id,
                                               reply_markup=await kb.for_text(original_shown=True, 
                                                                              voice_msg_id=voice_id))
        await translation_repo.upsert(chat_id, voice_id, reply_message_id=sent.message_id)
        await session.commit()

    finally:
        await release_voice(chat_id, voice_id)

@router_cb_reply.callback_query(F.data.startswith("show_trans:"))
async def cb_show_trans(callback: CallbackQuery,
                        translation_repo: TranslationRepo,
                        session: AsyncSession):
    await callback.answer()

    voice_id   = int(callback.data.split(":")[1])
    chat_id    = callback.message.chat.id
    clicked_id = callback.message.message_id

    rec = await translation_repo.fetch_by_msg(chat_id, voice_id)
    if not rec or not rec.original:
        await callback.message.reply("Оригинал не найден.")
        return

    if rec.reply_message_id and clicked_id not in (voice_id, rec.reply_message_id):
        await _try_remove_inline_keyboard(callback.bot, chat_id, clicked_id)
        return

    if not await try_acquire_voice(chat_id, voice_id):
        return

    try:
        await _try_remove_inline_keyboard(callback.bot, chat_id, clicked_id)
        await _try_remove_inline_keyboard(callback.bot, chat_id, voice_id)

        rec = await translation_repo.fetch_by_msg(chat_id, voice_id)

        if not rec.translation_text:
            try:
                translation = await translate_text(rec.original)
            except Exception:
                await callback.answer("Ошибка перевода.", show_alert=False)
                return
            await translation_repo.upsert(chat_id, voice_id, translated=translation)
            await session.commit()
            rec.translation_text = translation

        if rec.reply_message_id:
            try:
                await callback.bot.edit_message_text(chat_id=chat_id,
                                                     message_id=rec.reply_message_id,
                                                     text=rec.translation_text,
                                                     reply_markup=await kb.for_text(original_shown=False, 
                                                                                    voice_msg_id=voice_id))
            except Exception:
                await translation_repo.upsert(chat_id, voice_id, reply_message_id=None)
                await session.commit()
            else:
                return

        sent = await callback.bot.send_message(chat_id=chat_id,
                                               text=rec.translation_text,
                                               reply_to_message_id=voice_id,
                                               reply_markup=await kb.for_text(original_shown=False, voice_msg_id=voice_id))
        await translation_repo.upsert(chat_id, voice_id, reply_message_id=sent.message_id)
        await session.commit()

    finally:
        await release_voice(chat_id, voice_id)

@router_cb_reply.callback_query(F.data.startswith("hide:"))
async def cb_hide(callback: CallbackQuery,
                  translation_repo: TranslationRepo,
                  session: AsyncSession):
    await callback.answer()

    voice_id   = int(callback.data.split(":")[1])
    chat_id    = callback.message.chat.id
    clicked_id = callback.message.message_id

    rec = await translation_repo.fetch_by_msg(chat_id, voice_id)
    if rec and rec.reply_message_id and clicked_id not in (voice_id, rec.reply_message_id):
        await _try_remove_inline_keyboard(callback.bot, chat_id, clicked_id)
        return

    if not await try_acquire_voice(chat_id, voice_id):
        return

    try:
        await _try_remove_inline_keyboard(callback.bot, chat_id, clicked_id)

        rec = await translation_repo.fetch_by_msg(chat_id, voice_id)
        reply_id = rec.reply_message_id if rec else None

        if rec and reply_id:
            try:
                await callback.bot.delete_message(chat_id=chat_id, message_id=reply_id)
            except Exception:
                pass
            await translation_repo.upsert(chat_id, voice_id, reply_message_id=None)
            await session.commit()

        try:
            await callback.bot.edit_message_reply_markup(chat_id=chat_id,
                                                         message_id=voice_id,
                                                         reply_markup=await kb.for_voice(voice_id))
        except Exception:
            pass
    finally:
        await release_voice(chat_id, voice_id)