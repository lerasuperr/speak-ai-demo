from aiogram import Bot
from aiogram.types import BotCommand

COMMANDS_DICT = [
    ("start", "Старт"),
    ("settings", "Настройки"),
    ("premium", "Подписка Premium"),
    ("support", "Поддержка"),
    ("reset", "Перезапуск"),
]

async def set_default_commands(bot: Bot):
    commands = []
    for key, text in COMMANDS_DICT:
        commands.append(BotCommand(command=key, description=text))

    await bot.set_my_commands(commands)