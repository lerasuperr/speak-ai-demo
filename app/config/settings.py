from dataclasses import dataclass
from dotenv import load_dotenv, find_dotenv
import os

load_dotenv(find_dotenv())

def _require(name: str) -> str:
    v = os.getenv(name)
    if not v:
        raise RuntimeError(f"Missing required env var: {name}")
    return v

@dataclass(frozen=True)
class Settings:
    tg_token: str = os.getenv("TG_TOKEN", "")
    return_url: str = os.getenv("RETURN_URL", "")
    openai_api_key_technical: str = os.getenv("OPENAI_API_KEY_TECHNICAL", "")
    openai_api_key_conversational: str = os.getenv("OPENAI_API_KEY_CONVERSATIONAL", "")
    yookassa_shop_id: str = os.getenv("YOOKASSA_SHOP_ID", "")
    yookassa_api_key: str = os.getenv("YOOKASSA_API_KEY", "")
    database_url: str = _require("DATABASE_URL")  

settings = Settings()

def is_openai_enabled() -> bool:
    return bool(settings.openai_api_key_technical or settings.openai_api_key_conversational)

def is_tts_enabled() -> bool:
    return bool(os.getenv("GOOGLE_APPLICATION_CREDENTIALS"))

def is_payments_enabled() -> bool:
    return bool(settings.yookassa_api_key)