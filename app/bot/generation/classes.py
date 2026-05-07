from typing import Dict, List, TypedDict

class ChatKwargs(TypedDict, total=False):
    model: str
    messages: List[Dict[str, str]] | str
    temperature: float