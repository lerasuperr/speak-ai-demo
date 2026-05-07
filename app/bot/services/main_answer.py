import asyncio
from aiogram.types import Message
from aiogram.utils.chat_action import ChatActionSender

from app.bot.helpers.count_tokens import add_period_tokens_bg
from app.bot.generation.generators_openai import create_response
from app.bot.prompts.base import REPEAT_PROMPT
from app.bot.keyboards.keyboards import kb
from app.bot.database.session import async_session
from app.bot.prompts.technical_prompt import CORRECTIVE_PROMPT
from app.bot.services.user_service import UserProfile
from app.bot.services.create_voice import send_media, prepare_tts_payload
from app.bot.helpers.mini_helper import pick_prompts, wait_not_before
from app.bot.helpers.housekeeping import housekeeping, has_explanation
from app.bot.utils.errors import log_exception
from app.bot.utils.sheets.report_sheet import bg_increment_counter_existing

async def _generate_conversational(chat_id: int, 
                                   current_level: str,
                                   start: bool,
                                   current_topic: str | None,
                                   text: str | None = None) -> tuple[str, int]:
    system_prompt, start_prompt = await pick_prompts(current_level=current_level,
                                                      start=start,
                                                      current_topic=current_topic)
    
    response_conversational, conv_tokens = await create_response(
        part="conversational", 
        chat_id=chat_id, 
        text=text, 
        system_prompt=system_prompt, 
        start_prompt=start_prompt
    )
    
    conv_message = (response_conversational or "").strip()

    if not conv_message:
        raise ValueError("Пустой ответ conversational")

    return conv_message, conv_tokens
        
async def process_answer(message: Message,
                         user_profile: UserProfile,
                         voice_text: str | None = None,
                         free_comm: bool = False,
                         session_factory=async_session,
                         not_before: float | None = None):
    start = user_profile.start
    
    if free_comm and start == False:
        text = REPEAT_PROMPT
    else:
        text = message.text if not voice_text else voice_text

    chat_id = message.chat.id
    message_id = message.message_id
    bot = message.bot

    if not start and not free_comm:
        tech_task = asyncio.create_task(create_response(part="technical", 
                                                        chat_id=chat_id, 
                                                        text=text, 
                                                        system_prompt=CORRECTIVE_PROMPT)
        )
        conv_task = asyncio.create_task(_generate_conversational(chat_id=chat_id, 
                                                                 current_level=user_profile.level,
                                                                 start=start, 
                                                                 current_topic=user_profile.current_topic,
                                                                 text=text))
        tech_tokens = 0
        conv_tokens = 0

        if tech_task:
            try:
                async with ChatActionSender.typing(chat_id=chat_id, bot=bot):
                    response_technical, tech_tokens = await tech_task
            except Exception as e:
                await log_exception(e, message_id, chat_id, "response_technical")

            else:
                parts = [p.strip() for p in (response_technical or "").split('---')]
                first_message = parts[0] if len(parts) >= 1 else ""
                second_message = parts[1] if len(parts) == 2 else ""

                reply_markup = await kb.explanation_show(message_id) if await has_explanation(second_message) else None

                await wait_not_before(not_before)
                await message.answer(first_message, parse_mode="html", reply_markup=reply_markup)

                asyncio.create_task(housekeeping(bot, chat_id, message_id, first_message, second_message, session_factory))
            try:
                text_for_tts,  conv_tokens = await conv_task
            except Exception as e:
                await log_exception(e, message_id, chat_id, "response_conversational")
                return

            try:
                async with ChatActionSender.record_voice(chat_id=chat_id, bot=bot):
                    kind, payload, tmp_suf, fname = await prepare_tts_payload(message_id=message_id, 
                                                                              chat_id=chat_id, 
                                                                              text=text_for_tts, 
                                                                              voice=user_profile.voice,
                                                                              pace=user_profile.speed, 
                                                                              ai='gemini')
                    await send_media(message,
                                     payload,
                                     text_for_tts,
                                     kind=kind,
                                     small_filename=fname,
                                     tmp_suffix=tmp_suf,
                                     session_factory=session_factory,)
                    
                    total_tokens = tech_tokens + conv_tokens
                    asyncio.create_task(add_period_tokens_bg(chat_id, total_tokens))

            except Exception as e:
                await log_exception(e, message_id, chat_id, note="process_answer: Ошибка TTS")
                return
    else:
        try:
            text_for_tts, conv_tokens = await _generate_conversational(
                chat_id=chat_id, 
                current_level=user_profile.level,
                start=start, 
                current_topic=user_profile.current_topic,
                text=text
            )
        except Exception as e:
            await log_exception(e, message_id, chat_id, "response_conversational")
            return

        try:
            async with ChatActionSender.record_voice(chat_id=chat_id, bot=bot):
                kind, payload, tmp_suf, fname = await prepare_tts_payload(message_id=message_id, 
                                                                          chat_id=chat_id, 
                                                                          text=text_for_tts, 
                                                                          voice=user_profile.voice,
                                                                          pace=user_profile.speed, 
                                                                          ai='gemini')
            await wait_not_before(not_before)
            await send_media(message,
                             payload,
                             text_for_tts,
                             kind=kind,
                             small_filename=fname,
                             tmp_suffix=tmp_suf,
                             session_factory=session_factory)
            
            asyncio.create_task(add_period_tokens_bg(chat_id, conv_tokens))

        except Exception as e:
            await log_exception(e, message_id, chat_id, "process_answer: Ошибка отправки аудио")
    
    bg_increment_counter_existing(user_profile.tg_id, field="bot_messages")