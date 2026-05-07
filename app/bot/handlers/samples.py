import re

from app.bot.handlers.const import TXT_LEVEL_TITLE, TXT_SPEED_TITLE, TXT_TOPIC_TITLE, TXT_VOICE_TITLE
from app.bot.keyboards.keyboards import kb

PATTERN_ANY = re.compile(r'^(?P<kind>level|speed|voice|topic)_(?P<key>[^:]+)(?::(?P<section>[^:]+))?$')

TITLES = {
    "level": TXT_LEVEL_TITLE,
    "speed": TXT_SPEED_TITLE,
    "voice": TXT_VOICE_TITLE,
}

TITLES_EX = {
    **TITLES,
    "topic": TXT_TOPIC_TITLE,
}

KEYBOARDS = {
    "level": kb.level,
    "speed": kb.speed,
    "voice": kb.voice,
}

USER_FIELD = {
    "level": "level",
    "speed": "speed",
    "voice": "voice",
    "topic": "current_topic"
}