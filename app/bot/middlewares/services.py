from aiogram import BaseMiddleware
from app.bot.services.app_services import AppServices
from app.bot.services.user_service import UserService
from app.bot.database.repos.explanation_repo import ExplanationRepo
from app.bot.database.repos.translation_repo import TranslationRepo
from app.bot.database.repos.chat_message_repo import ChatMessageRepo
from app.bot.database.repos.recurring_profile_repo import RecurringProfileRepo

class ServicesMiddleware(BaseMiddleware):
    def __init__(self, services: AppServices):
        super().__init__()
        self.services = services

    async def __call__(self, handler, event, data):
        session = data["session"]

        data["user_service"] = UserService(session, ttl_seconds=300)
    
        data["explanation_repo"] = ExplanationRepo(session)
        data["translation_repo"] = TranslationRepo(session)
        data["chat_message_repo"] = ChatMessageRepo(session)
        data["recurring_repo"] = RecurringProfileRepo(session)
        
        data["openai_tech"] = self.services.openai_tech()
        data["openai_conv"] = self.services.openai_conv()

        return await handler(event, data)
