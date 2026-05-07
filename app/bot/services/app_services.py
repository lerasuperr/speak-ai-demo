from typing import Optional
from openai import AsyncOpenAI
from app.config.settings import settings

class AppServices:
    def __init__(self) -> None:
        self._openai_tech: Optional[AsyncOpenAI] = None
        self._openai_conv: Optional[AsyncOpenAI] = None

    def openai_tech(self) -> AsyncOpenAI:
        if not settings.openai_api_key_technical:
            return None
        if self._openai_tech is None:
            self._openai_tech = AsyncOpenAI(api_key=settings.openai_api_key_technical)
        return self._openai_tech

    def openai_conv(self) -> AsyncOpenAI:
        if not settings.openai_api_key_technical:
            return None
        if self._openai_conv is None:
            self._openai_conv = AsyncOpenAI(api_key=settings.openai_api_key_conversational)
        return self._openai_conv

    async def aclose(self) -> None:
        if self._openai_tech is not None:
            await self._openai_tech.close()
        if self._openai_conv is not None:
            await self._openai_conv.close()
