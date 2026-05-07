import asyncio
from typing import Set, Tuple

_busy_keys: Set[Tuple[int, int]] = set()
_guard = asyncio.Lock()

async def try_acquire_voice(chat_id: int, voice_id: int) -> bool:
    key = (chat_id, voice_id)
    async with _guard:
        if key in _busy_keys:
            return False
        _busy_keys.add(key)
        return True

async def release_voice(chat_id: int, voice_id: int) -> None:
    key = (chat_id, voice_id)
    async with _guard:
        _busy_keys.discard(key)
