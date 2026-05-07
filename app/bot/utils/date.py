from __future__ import annotations
import calendar
from datetime import datetime, date
from zoneinfo import ZoneInfo
from typing import Optional, Literal

DEFAULT_TZ = "Europe/Moscow"
DATE_FMT = "%d.%m.%Y"
DATETIME_FMT = "%H:%M %d.%m.%y"

Plan = Literal["month", "year"]

def today_str(tz: str = DEFAULT_TZ, fmt: str = DATE_FMT, time: bool = False) -> str:
    if time: 
        fmt = DATETIME_FMT
    return datetime.now(ZoneInfo(tz)).strftime(fmt)

def parse_dmy(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    return datetime.strptime(s, "%d.%m.%Y").date()

def format_dmy(d: Optional[date]) -> Optional[str]:
    return d.strftime("%d.%m.%Y") if d else None

def _add_months(d: date, months: int) -> date:
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    last_day = calendar.monthrange(y, m)[1]
    return date(y, m, min(d.day, last_day))

def calc_end_from_start(start: date, plan: Plan) -> date:
    if plan == "month":
        return _add_months(start, 1)
    elif plan == "year":
        return _add_months(start, 12)
    else:
        raise ValueError("plan must be 'month' or 'year'")
    
def is_subscription_active(subscription_end: date | None) -> bool:
    if subscription_end is None:
        return False

    return subscription_end >= date.today()