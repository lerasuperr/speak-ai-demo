import asyncio
from deep_translator import GoogleTranslator

async def translate_text(text: str, src: str = "auto", dst: str = "ru") -> str:
    if not text.strip():
        return text

    loop = asyncio.get_running_loop()
    
    def _sync():
        return GoogleTranslator(source=src, target=dst).translate(text)
    return await loop.run_in_executor(None, _sync)