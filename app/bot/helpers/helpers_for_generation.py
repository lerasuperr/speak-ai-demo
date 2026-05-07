from typing import List, Dict, Optional
from app.bot.database.repos.chat_message_repo import ChatMessageRepo
from app.bot.database.session import async_session

async def build_messages(
    chat_id: int,
    system_prompt: str,
    new_user_message: str | None,
    keep_last_pairs: int = 5,
    cold_start_fallback: str = "Start the conversation with a simple greeting and an easy question.",
) -> List[Dict[str, str]]:

    async with async_session() as session:
        pairs = await ChatMessageRepo(session).last_pairs(chat_id, keep_last_pairs)

    if not pairs and not (new_user_message and new_user_message.strip()):
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": cold_start_fallback},
        ]

    messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]

    for p in pairs:
        if p.user:
            messages.append({"role": "user", "content": p.user})
        if p.assistant:
            messages.append({"role": "assistant", "content": p.assistant})
    
    if new_user_message and new_user_message.strip():
        messages.append({"role": "user", "content": new_user_message})

    return messages

async def build_technical_messages(chat_id: int,
                                   system_prompt: str, 
                                   user_message: str) -> list[dict[str, str]]:
    msgs: List[Dict[str, str]] = [
        {"role": "system", "content": system_prompt},
    ]

    prev_assistant: Optional[str] = None

    async with async_session() as session:
        prev_assistant = await ChatMessageRepo(session).last_assistant_text(chat_id)

    if prev_assistant:
        msgs.append({"role": "assistant", "content": prev_assistant})
    
    msgs.append({"role": "user", "content": user_message})

    return msgs

async def store_pair_task(chat_id: int,
                          user_text: str,
                          assistant_text: str,
                          keep_last_pairs: int = 5) -> None:
    async with async_session() as session:
        repo = ChatMessageRepo(session)
        await repo.add(chat_id, user_text, assistant_text, keep_last_pairs)
        await session.commit()

def looks_incomplete(exp: str) -> bool:
    if len(exp) < 15:
        return True
    if not any(ch in exp for ch in ".!?"):
        return True
    return False