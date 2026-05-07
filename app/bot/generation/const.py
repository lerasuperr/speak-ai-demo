MODEL_NAME = "gemini-2.5-flash-tts"
LANGUAGE_CODE = "en-US"
DEFAULT_SAMPLE_RATE = 24000

SPEED_PROMPTS = {
    "slow": (
        ""
    ),
    "mid": (
        ""
    ),
    "fast": (
        ""
    ),
}

DEFAULT_VOICE_OPENAI = "alloy"
GEMINI_TO_OPENAI = {
    "callirrhoe": "alloy",
    "iapetus":    "verse",
}

OPENAI_TTS_URL = "https://api.openai.com/v1/audio/speech"
MODEL_TTS_OPENAI = "gpt-4o-mini-tts" 
PREFERRED_FORMAT = "opus"

ASR_TIMEOUT = 120

MODEL_CONVERSATIONAL_OPENAI = "gpt-4o-mini"

CONVERSATIONAL_TOKENS = 50

MODEL_TECHNICAL_OPENNAI = "gpt-4o-mini"
TECHNICAL = 'technical'
CORRECTIVE_TOKENS = 256
EXPLANATION_TOKENS = 256

TECHNICAL_JSON_SCHEMA = {
    "type": "object",
    "properties": {
       
    },
    "required": [
     
    ],
    "additionalProperties": False
}

GOOD_VOICE_TXT = {
    "correction" : "✅ Все супер! Ошибок нет",
    "explanation" : "no"
}
