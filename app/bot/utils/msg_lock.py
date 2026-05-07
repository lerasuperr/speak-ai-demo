import asyncio
from typing import Dict, Tuple

_msg_locks: Dict[Tuple[int, int], asyncio.Lock] = {}

def lock_for_msg(chat_id: int, message_id: int) -> asyncio.Lock:
    return _msg_locks.setdefault((chat_id, message_id), asyncio.Lock())
