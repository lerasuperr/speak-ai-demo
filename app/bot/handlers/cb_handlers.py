import asyncio
from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery
from aiogram.fsm.context import FSMContext

from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.database.models import ChatMessage
from app.bot.database.repos.chat_message_repo import ChatMessageRepo
from app.bot.database.repos.recurring_profile_repo import RecurringProfileRepo
from app.bot.handlers.const import (AUTOPAYMENT_CANCELED_TXT, AUTOPAYMENT_NOT_FOUND_TXT, CANCEL_AUTOPAYMENT_TXT, 
                                    COMMUNICATION_OPTION_TXT, END_DIALOG_TEXT, ERROR_TXT, LATER_TXT, PRICE_TXT, TXT_SETTINGS)
from app.bot.handlers.samples import *
from app.bot.helpers.housekeeping import delete_this_and_prev
from app.bot.helpers.mini_answers import limit_txt, plan_amount, plan_end, plan_text, successful_payment
from app.bot.helpers.mini_helper import build_premium_view, maybe_send_support_reply
from app.bot.helpers.payment import watch_payment
from app.bot.keyboards.keyboards import kb
from app.bot.services.main_answer import process_answer
from app.bot.services.user_service import UserService, UserProfile
from app.bot.states.dialogue import StateBot
from app.bot.utils.date import is_subscription_active
from app.bot.utils.errors import log_exception
from app.bot.utils.payment_yookassa import create_payment
from app.bot.utils.sheets.report_sheet import bg_increment_counter_existing
from app.config import settings

router_cb = Router()

@router_cb.callback_query(F.data.startswith("start"))
async def c_communication(callback: CallbackQuery):
    await callback.answer()

    message = callback.message
    has_arg = callback.data.startswith("start:")
    kwargs = {"text": COMMUNICATION_OPTION_TXT,
              "parse_mode": "html",
              "reply_markup": await kb.communication()}

    sender = message.edit_text if has_arg else message.answer
    await sender(**kwargs)

@router_cb.callback_query(F.data == "end:continue")
async def end_continue(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(limit_txt(), parse_mode="html", reply_markup=await kb.plan())

@router_cb.callback_query(F.data == "end:later")
async def end_later(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(LATER_TXT, reply_markup=await kb.end_dialog())

@router_cb.callback_query(StateFilter(None), F.data == 'free_comm')
async def free_comm_start(callback: CallbackQuery, 
                          state: FSMContext,
                          session: AsyncSession,
                          user_profile: UserProfile,
                          user_service: UserService,
                          chat_message_repo: ChatMessageRepo):
    await callback.answer()
    await state.set_state(StateBot.busy)

    message = callback.message
    chat_id = message.chat.id
    message_id = message.message_id

    try:
        await delete_this_and_prev(callback, count=1)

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

        fresh = None
        if user_profile.current_topic:
            try:
                await user_service.set_user_option(user_profile.tg_id, "current_topic", None)
            except Exception as e:
                await log_exception(e, message_id, chat_id, "in user_profile.current_topic")

        try:
            fresh = await user_service.set_start(user_profile.tg_id, True)
            await chat_message_repo.purge_chat_data(chat_id, models=(ChatMessage, ))
            await session.commit()
        except Exception as e:
            await log_exception(e, message_id, chat_id, "in set_start or purge_chat_data")
        else:
            if fresh:
                user_profile = fresh
        try:
            await process_answer(message=message,
                                 user_profile=user_profile, 
                                 free_comm=True,
                                 not_before=not_before)
        except Exception as e:
            await log_exception(e, message_id, chat_id, "process_answer_in_cb")
            await message.answer(ERROR_TXT)
        else:
            bg_increment_counter_existing(user_profile.tg_id, field="text_messages")

            if not user_profile.subscription_end:
                await user_service.update_limit(user_profile.tg_id, user_profile.limit)

    finally:
        await state.clear()
        if user_profile.start:
            await user_service.set_start(user_profile.tg_id, False)

@router_cb.callback_query(StateFilter(None), F.data == 'topics')
async def c_topics(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(TXT_TOPIC_TITLE,
                                     reply_markup=await kb.topics_root())

@router_cb.callback_query(F.data.startswith("topics_section:"))
async def c_topics_section(callback: CallbackQuery, user_profile: UserProfile):
    await callback.answer()
    section = callback.data.split(":", 1)[1]
    selected = user_profile.current_topic if user_profile else None
    await callback.message.edit_text(TITLES_EX["topic"], parse_mode="html",
                                     reply_markup=await kb.topics_section(section, selected))

@router_cb.callback_query(StateFilter(None), F.data.regexp(PATTERN_ANY))
async def pick_any(callback: CallbackQuery,
                   session: AsyncSession,
                   user_service: UserService,
                   user_profile: UserProfile,
                   chat_message_repo: ChatMessageRepo,
                   state: FSMContext):
    m = PATTERN_ANY.match(callback.data)
    if not m:
        return

    kind    = m["kind"]     # level|speed|voice|topic
    key     = m["key"]
    section = m["section"]  # None для не-topic

    user_field = USER_FIELD.get(kind, "current_topic" if kind == "topic" else None)
    current_value = getattr(user_profile, user_field, None) if user_field else None
    is_topic = (kind == "topic")
    is_same  = (current_value == key) if user_field else False

    try:
        if is_topic and is_same:
            await callback.answer("Перезапускаю тему…")
        elif is_topic:
            await callback.answer("Тема выбрана")
        elif current_value == key:
            await callback.answer("Этот вариант уже выбран")
            return
        else:
            await callback.answer("Сохранено")
    except Exception:
        pass
    
    if is_topic:
        await state.set_state(StateBot.busy)

    async with user_service._lock(user_profile.tg_id):
        try:
            message = callback.message

            if is_topic:
                if not is_same:
                    fresh = await user_service.set_user_option(user_profile.tg_id, "current_topic", key)
                    if not fresh:
                        return
                    user_profile = fresh

                    await message.edit_text(TITLES_EX["topic"], parse_mode="html",
                                            reply_markup=await kb.topics_section(section, key))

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
                
                chat_id    = message.chat.id
                message_id = message.message_id

                await chat_message_repo.purge_chat_data(chat_id, models=(ChatMessage,))
                await session.commit()

                fresh = await user_service.set_start(user_profile.tg_id, True)
                if fresh:
                    user_profile = fresh

                try:
                    await process_answer(message=message, 
                                         user_profile=user_profile, 
                                         not_before=not_before)
                except Exception as e:
                    await log_exception(e, message_id, chat_id, "process_answer_in_pick_any")
                    await message.answer(ERROR_TXT)
                else:
                    bg_increment_counter_existing(user_profile.tg_id, field="text_messages")

                    if not user_profile.subscription_end:
                        await user_service.update_limit(user_profile.tg_id, user_profile.limit)
                finally:
                    await user_service.set_start(user_profile.tg_id, False)

            else:
                if not is_same:
                    ok = await user_service.set_user_option(user_profile.tg_id, kind, key)
                    if not ok:
                        return
                    await message.edit_text(TITLES[kind], parse_mode="html",
                                            reply_markup=await KEYBOARDS[kind](selected=key))
                return
        finally:
            if is_topic:
                await state.clear()

@router_cb.callback_query(StateBot.busy)
async def while_busy_cb(callback: CallbackQuery):
    await callback.answer()
        
@router_cb.callback_query(F.data.startswith("settings_"))
async def from_settings(callback: CallbackQuery, user_profile: UserProfile):
    await callback.answer()
    name = callback.data.removeprefix("settings_")
    if name == "level":
        await callback.message.edit_text(TXT_LEVEL_TITLE,
                                         reply_markup=await kb.level(selected=user_profile.level))
    elif name == "speed":
        await callback.message.edit_text(TXT_SPEED_TITLE,
                                         reply_markup=await kb.speed(selected=user_profile.speed))
    elif name == "voice":
        await callback.message.edit_text(TXT_VOICE_TITLE,
                                         reply_markup=await kb.voice(selected=user_profile.voice))
    elif name == "talk_mode":
        await callback.message.edit_text(COMMUNICATION_OPTION_TXT, parse_mode="html",
                                         reply_markup=await kb.communication())

@router_cb.callback_query(F.data.startswith("go_back:"))
async def go_back(callback: CallbackQuery):
    await callback.answer()
    target = callback.data.split(":", 1)[1]

    if target == "settings_root":
        await callback.message.edit_text(TXT_SETTINGS,
                                         reply_markup=await kb.settings(root=True))
        return

    if target == "topics_root":
        await callback.message.edit_text(TXT_TOPIC_TITLE,
                                         reply_markup=await kb.topics_root())
        return

    if target == "close":
        await delete_this_and_prev(callback)
        return

@router_cb.callback_query(F.data == 'price')
async def c_price(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(PRICE_TXT, parse_mode="html", reply_markup=await kb.plan())

@router_cb.callback_query(F.data.startswith("plan:"))
async def c_pay(callback: CallbackQuery,
                user_profile: UserProfile,
                user_service: UserService):
    await callback.answer()

    plan = callback.data.split(":", 1)[1]

    if not settings.is_payments_enabled():
        payment_id = -1
        reply_markup = await kb.mock_payment()
    else:
        payment_url, payment_id = await create_payment(user_profile.tg_id, plan_amount(plan), plan_end(plan))
        reply_markup = await kb.payment(payment_url)

    await callback.message.edit_text(plan_text(plan), 
                                     parse_mode="html", 
                                     disable_web_page_preview=True, 
                                     reply_markup=reply_markup)

    kwargs = {"payment_id": payment_id, 
              "bot": callback.bot,
              "tg_id": user_profile.tg_id,
              "chat_id": callback.message.chat.id,
              "username": callback.from_user.username,
              "plan": plan,
              "user_service": user_service}

    asyncio.create_task(watch_payment(**kwargs))

@router_cb.callback_query(F.data == "mock_pay")
async def cb_mock_pay(callback: CallbackQuery,
                      user_profile: UserProfile):
    await callback.answer()
    await callback.message.edit_text(successful_payment(plan_end(user_profile.subscription_plan)))

@router_cb.callback_query(F.data == "autopay:cancel")
async def cb_autopay_cancel(callback: CallbackQuery,
                            user_profile: UserProfile,
                            recurring_repo: RecurringProfileRepo):
    await callback.answer()

    if not await recurring_repo.has_active(user_profile.tg_id):
        text, reply_markup = await build_premium_view(user_profile, recurring_repo)
        try:
            await callback.message.edit_text(text, parse_mode="html", reply_markup=reply_markup)
        except Exception:
            pass
        return

    try:
        await callback.message.edit_text(CANCEL_AUTOPAYMENT_TXT,
                                         reply_markup=await kb.cancel_subscription_confirm())
    except Exception:
        pass

@router_cb.callback_query(F.data == "autopay:confirm")
async def cb_autopay_confirm(callback: CallbackQuery,
                             user_profile: UserProfile,
                             recurring_repo: RecurringProfileRepo):
    await callback.answer()

    ok = await recurring_repo.block(user_profile.tg_id)

    try:
        await callback.message.edit_text(AUTOPAYMENT_CANCELED_TXT if ok else AUTOPAYMENT_NOT_FOUND_TXT)
    except Exception:
        pass

@router_cb.callback_query(F.data == "autopay:back")
async def cb_autopay_back(callback: CallbackQuery,
                          user_profile: UserProfile,
                          recurring_repo: RecurringProfileRepo):
    await callback.answer()

    text, reply_markup = await build_premium_view(user_profile, recurring_repo)

    try:
        await callback.message.edit_text(text, parse_mode="html", reply_markup=reply_markup)
        
    except Exception:
        pass