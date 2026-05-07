from aiogram import BaseMiddleware
from typing import Callable, Dict, Any, Awaitable

class UserContextMiddleware(BaseMiddleware):
    async def __call__(self,
                       handler: Callable[[Any, Dict[str, Any]], Awaitable[Any]],
                       event: Any,
                       data: Dict[str, Any],) -> Any:
        user_service = data.get("user_service")
        from_user = data.get("event_from_user")

        if not user_service or not from_user:
            return await handler(event, data)
        
        tg_id = from_user.id

        existed_before = await user_service.user_exists(tg_id)
        data["user_existed_before"] = existed_before

        profile = await user_service.ensure_user(tg_id=tg_id)
        data["user_profile"] = profile

        return await handler(event, data)