from app.bot.keyboards.const import TOPIC_ITEMS

DEFAULT_LEVEL = "beginner"
DEFAULT_SPEED = "mid"
DEFAULT_VOICE = "callirrhoe"
DEFAULT_LIMIT = 5
DEFAULT_SUBSCRIPTION = None
DEFAULT_PLAN = None
DEFAULT_TOPIC = None
CHECK = " ✅"

ALLOWED_LEVELS = {"beginner", "intermediate", "advanced"}
ALLOWED_SPEEDS = {"slow", "mid", "fast"}
ALLOWED_VOICES = {"callirrhoe", "iapetus"}

ALLOWED_TOPICS: set[str] = {
    key
    for items in TOPIC_ITEMS.values()
    for key, _ in items
}

ALLOWED_FIELDS: dict[str, set[str]] = {
    "level": ALLOWED_LEVELS,
    "speed": ALLOWED_SPEEDS,
    "voice": ALLOWED_VOICES,
    "current_topic": ALLOWED_TOPICS,
}

