from typing import Optional
from app.bot.services.app_services import AppServices

_services: Optional[AppServices] = None

def set_services(services: AppServices) -> None:
    global _services
    _services = services

def get_services() -> AppServices:
    if _services is None:
        raise RuntimeError("AppServices is not initialized (call set_services() in __main__)")
    return _services
