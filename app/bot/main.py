import asyncio
import logging
import os
from aiogram import Bot, Dispatcher

from app.config.settings import settings
from app.bot.commands import set_default_commands
from app.bot.database.session import async_main
from app.bot.handlers.cmd_handlers import router_cmd
from app.bot.handlers.msg_handlers import router_msg
from app.bot.handlers.cb_handlers import router_cb
from app.bot.handlers.cb_handlers_reply import router_cb_reply
from app.bot.handlers.cb_handlers_explain import router_cb_explain
from app.bot.middlewares.db_session import DbSessionMiddleware
from app.bot.middlewares.services import ServicesMiddleware
from app.bot.middlewares.user_context import UserContextMiddleware
from app.bot.services.app_services import AppServices
from app.bot.services.locator import set_services

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, LOG_LEVEL, logging.INFO))
logger = logging.getLogger(__name__)

async def run_async() -> None:
    logger.info("Bootstrapping database…")
    await async_main()

    logger.info("Creating service container…")
    app_services = AppServices()
    set_services(app_services)

    logger.info("Starting bot polling…")
    bot = Bot(token=settings.tg_token)
    await set_default_commands(bot)

    dp = Dispatcher()
    dp.include_routers(router_cmd,
                       router_msg,
                       router_cb,
                       router_cb_explain,
                       router_cb_reply)
    
    dp.update.middleware(DbSessionMiddleware())
    dp.update.middleware(ServicesMiddleware(app_services))
    dp.update.middleware(UserContextMiddleware())

    try:
        await dp.start_polling(bot, skip_updates=False)
    finally:
        logger.info("Shutting down gracefully…")
        await app_services.aclose()
        await bot.session.close()

def run() -> None:
    asyncio.run(run_async())
