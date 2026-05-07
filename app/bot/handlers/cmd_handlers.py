from aiogram import Router
from aiogram.filters import CommandStart, Command, CommandObject
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.database.models import ChatMessage
from app.bot.database.repos.chat_message_repo import ChatMessageRepo
from app.bot.database.repos.recurring_profile_repo import RecurringProfileRepo
from app.bot.handlers.const import SUPPORT_TXT, TXT_SETTINGS
from app.bot.helpers.mini_answers import send_greeting
from app.bot.helpers.housekeeping import pac_explanations, pac_translation
from app.bot.helpers.mini_helper import build_premium_view
from app.bot.keyboards.keyboards import kb
from app.bot.services.user_service import UserProfile, UserService
from app.bot.utils.sheets.ads_sheet import bg_ads_append_aux, bg_ads_upsert_link_count
from app.bot.utils.sheets.report_sheet import bg_upsert_user_basic

router_cmd = Router()

@router_cmd.message(CommandStart())
async def cmd_start(message: Message, 
                    command: CommandObject,
                    user_existed_before: bool,
                    user_profile: UserProfile,
                    user_service: UserService):
    await send_greeting(message, user_profile.start, user_profile.subscription_end)

    await user_service.set_start(user_profile.tg_id, False)
    
    tg_id = message.from_user.id
    args = command.args or ""

    if args and not user_existed_before:
        bot_username = (await message.bot.get_me()).username
        deep_link_url = f"https://t.me/{bot_username}?start={args}"

        bg_ads_append_aux(link=deep_link_url, tg_id=tg_id)
        bg_ads_upsert_link_count(link=deep_link_url)

    bg_upsert_user_basic(user_id=user_profile.tg_id,
                         username=message.from_user.username,
                         start_date=user_profile.start_date)

@router_cmd.message(Command('premium'))
async def cmd_pay(message: Message,
                  user_profile: UserProfile,
                  recurring_repo: RecurringProfileRepo):
    text, reply_markup = await build_premium_view(user_profile, recurring_repo)
    await message.answer(text, parse_mode="html", reply_markup=reply_markup)

@router_cmd.message(Command('settings'))  
async def cmd_settings(message: Message):
    await message.answer(TXT_SETTINGS, 
                        reply_markup=await kb.settings(root=True))

@router_cmd.message(Command('support'))  
async def cmd_support(message: Message):
    await message.answer(SUPPORT_TXT)

@router_cmd.message(Command('reset'))
async def cmd_reset(message: Message,
                    session: AsyncSession,
                    chat_message_repo: ChatMessageRepo,
                    user_service: UserService,
                    user_profile: UserProfile):
    
    await send_greeting(message, user_profile.start, user_profile.subscription_end)

    chat_id = message.chat.id
    bot = message.bot
    tg_id = message.from_user.id

    await chat_message_repo.purge_chat_data(chat_id, models=(ChatMessage, ))
    await session.commit()
    await pac_explanations(bot, chat_id, keep=-1)
    await pac_translation(bot, chat_id, keep=-1)
    await user_service.reset_user_defaults(tg_id)

    fresh = await user_service.set_start(user_profile.tg_id, False)
    if fresh:
        user_profile = fresh
    
    bg_upsert_user_basic(user_id=user_profile.tg_id,
                         username=message.from_user.username,
                         start_date=user_profile.start_date)