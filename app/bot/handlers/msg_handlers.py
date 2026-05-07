from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.enums import ContentType
from aiogram.utils.chat_action import ChatActionSender

from app.bot.handlers.const import END_DIALOG_TEXT, ERROR_TXT, LONG_VOICE_TXT
from app.bot.helpers.mini_answers import limit_txt
from app.bot.helpers.mini_helper import maybe_send_support_reply
from app.bot.keyboards.keyboards import kb
from app.bot.states.dialogue import StateBot
from app.bot.services.main_answer import process_answer
from app.bot.services.create_transcribe import download_voice_bytes, opus_ogg_to_wav_bytes
from app.bot.services.user_service import UserProfile, UserService
from app.bot.generation.generators_openai import transcribe_wav
from app.bot.utils.date import is_subscription_active
from app.bot.utils.errors import log_exception
from app.bot.utils.sheets.report_sheet import bg_increment_counter_existing

router_msg = Router()

@router_msg.message(StateFilter(None), F.text)
async def generate_answer(message: Message, 
                          state: FSMContext,
                          user_profile: UserProfile,
                          user_service: UserService):
    await state.set_state(StateBot.busy)

    try:
        if not is_subscription_active(user_profile.subscription_end):
            if user_profile.limit < 0:
                await message.answer(limit_txt(), parse_mode="html", reply_markup=await kb.plan())
                return

            if user_profile.limit == 0:
                await message.answer(END_DIALOG_TEXT, reply_markup=await kb.end_dialog(True))
                await user_service.update_limit(user_profile.tg_id, user_profile.limit)
                return

            support_at = await maybe_send_support_reply(message, user_profile.limit)
            not_before = support_at + 5 if support_at else None
        else:
            not_before = None

        await process_answer(message=message, 
                             user_profile=user_profile, 
                             not_before=not_before)
        
    except Exception as e:
        await message.answer(ERROR_TXT)
        await log_exception(e, message.message_id, message.chat.id, "process_answer_with_text")
    else:
        bg_increment_counter_existing(user_profile.tg_id, field="text_messages")

        if not user_profile.subscription_end:
            await user_service.update_limit(user_profile.tg_id, user_profile.limit)
    finally:
        try:
            await state.clear()
        except Exception:
            await log_exception(e, message=message, note="state_clear")


@router_msg.message(StateFilter(None), F.content_type == ContentType.VOICE)
async def generate_answer_from_voice(message: Message, 
                                     state: FSMContext,
                                     user_profile: UserProfile,
                                     user_service: UserService):
    await state.set_state(StateBot.busy)

    try: 
        if not is_subscription_active(user_profile.subscription_end):
            if user_profile.limit < 0:
                await message.answer(limit_txt(), parse_mode="html", reply_markup=await kb.plan())
                return

            if user_profile.limit == 0:
                await message.answer(END_DIALOG_TEXT, reply_markup=await kb.end_dialog(True))
                await user_service.update_limit(user_profile.tg_id, user_profile.limit)
                return

            support_at = await maybe_send_support_reply(message, user_profile.limit)
            not_before = support_at + 5 if support_at else None
        else:
            not_before = None
        
        async with ChatActionSender.typing(chat_id=message.chat.id, bot=message.bot):
            try:
                ogg_bytes = await download_voice_bytes(message)
            except Exception as e:
                await log_exception(e, message=message, note="download_voice_bytes (не удалось скачать voice)")
                await message.answer(LONG_VOICE_TXT)
                return
            try:
                wav_bytes = await opus_ogg_to_wav_bytes(ogg_bytes)
            except Exception as e:
                await log_exception(e, message=message, note="opus_ogg_to_wav_bytes (ошибка конвертации аудио. Убедитесь, что установлен ffmpeg)")
                await message.answer(ERROR_TXT)
                return
            try:
                result_text = await transcribe_wav(wav_bytes)
            except Exception as e:
                await log_exception(e, message=message, note="transcribe_wav")
                await message.answer(ERROR_TXT)
                return
        try:
            await process_answer(message=message, 
                                 user_profile=user_profile, 
                                 voice_text=result_text,
                                 not_before=not_before)
        except Exception as e:
            await log_exception(e, message=message, note="process_answer_with_voice")
            await message.answer(ERROR_TXT)
            return
        else:
            bg_increment_counter_existing(user_profile.tg_id, field="voice_messages")

            if not user_profile.subscription_end:
                await user_service.update_limit(user_profile.tg_id, user_profile.limit)
    finally:
        try:
            await state.clear()
        except Exception:
            await log_exception(e, message=message, note="state_clear")

@router_msg.message(StateBot.busy)
async def wait_response():
    return