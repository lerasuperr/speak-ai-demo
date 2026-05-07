import os
from app.bot.database.default import DEFAULT_VOICE
from app.bot.generation.const import GEMINI_TO_OPENAI, DEFAULT_VOICE_OPENAI

TTS_PROVIDER = (os.getenv("TTS_PROVIDER") or "gemini").lower()

def pick_provider(p: str | None) -> str:
    p = (p or TTS_PROVIDER).lower()
    return "openai" if p == "openai" else "gemini"

def map_gender_equivalent_for_openai(gemini_voice: str | None) -> str:
    v = (gemini_voice or DEFAULT_VOICE).lower()
    return GEMINI_TO_OPENAI.get(v, DEFAULT_VOICE_OPENAI)