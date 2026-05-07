from datetime import timedelta
from dateutil.relativedelta import relativedelta

SURVEY_URL = ""

SURVEY_TXT = (
    ""
)

DISCOUNT_TXT = (
    ""
)

def survey_bonus(plan_txt: str) -> str: 
    return f"Поздравляем! Вам подарили {plan_txt} подписки ❤️🎁"

DEFAULT_TZ = "Europe/Moscow"

NUDGE_SCHEDULE = [
    (timedelta(hours=2),  ""),
    (timedelta(days=1),   ""),
    (timedelta(days=2),   ""),
    (timedelta(days=3),   ""),
    (timedelta(days=4),   ""),
    (timedelta(days=7),   ""),
    (timedelta(days=14),  ""),
    (timedelta(days=21),  ""),
    (relativedelta(months=1),  ""),
    (relativedelta(months=2),  ""),
    (relativedelta(months=3),  ""),
    (relativedelta(months=4),  ""),
    (relativedelta(months=5),  ""),
    (relativedelta(months=6),  ""),
    (relativedelta(months=7),  ""),
    (relativedelta(months=8),  ""),
    (relativedelta(months=9),  ""),
    (relativedelta(months=10), ""),
    (relativedelta(months=11), ""),
    (relativedelta(months=12), ""),
]