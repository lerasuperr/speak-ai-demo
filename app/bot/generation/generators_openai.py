import asyncio
import json
import os
from typing import Optional
import aiohttp
from openai import AsyncOpenAI
from openai.types.chat.chat_completion import ChatCompletion
from openai.types.completion_usage import CompletionUsage

from app.bot.generation.generate_explanation_openai import generate_explanation_ru
from app.bot.utils.html_diff import make_html_diff
from app.bot.utils.text_normalizer import normalize_text
from app.config import settings
from app.bot.generation.classes import ChatKwargs
from app.bot.generation.const import (ASR_TIMEOUT, CONVERSATIONAL_TOKENS, CORRECTIVE_TOKENS, DEFAULT_VOICE_OPENAI, GOOD_VOICE_TXT, 
                                      MODEL_CONVERSATIONAL_OPENAI, MODEL_TECHNICAL_OPENNAI, 
                                      MODEL_TTS_OPENAI, OPENAI_TTS_URL, PREFERRED_FORMAT, TECHNICAL, TECHNICAL_JSON_SCHEMA)
from app.bot.helpers.helpers_for_generation import build_messages, build_technical_messages, store_pair_task
from app.bot.services.locator import get_services
from app.bot.utils.errors import log_exception
from app.bot.utils.extract_text import extract_text_from_asr_response
from app.bot.utils.sheets.report_sheet import bg_add_token_usage_existing

ASR_MODEL = os.getenv("ASR_MODEL", "gpt-4o-mini-transcribe")

async def tts_request_via_sdk(text: str, 
                              voice: str = DEFAULT_VOICE_OPENAI, 
                              response_format: str = PREFERRED_FORMAT,
                              *,
                              client: Optional[AsyncOpenAI] = None,) -> bytes:
    try:
        client = client or get_services().openai_tech()
        resp = await client.audio.speech.create(
            model=MODEL_TTS_OPENAI,
            voice=voice,
            input=text,
            response_format=response_format
        )
    except Exception as e:
        resp = None
        await log_exception(e, message=None, note="tts_request_via_sdk: response")

    if resp is not None:
        if isinstance(resp, (bytes, bytearray)):
            return bytes(resp)
        
        read = getattr(resp, "read", None)

        if callable(read):
            result = read()

            if asyncio.iscoroutine(result):
                return await result
            else:
                return result
            
        content = getattr(resp, "content", None) or getattr(resp, "data", None)

        if isinstance(content, (bytes, bytearray)):
            return bytes(content)
        
    api_key = settings.openai_api_key_conversational or settings.openai_api_key_technical
    if not api_key:
        raise RuntimeError("No OpenAI API key for TTS fallback")
        
    headers = {"Authorization": f"Bearer {api_key}", 
               "Content-Type": "application/json"}
    
    payload = {"model": MODEL_TTS_OPENAI,
               "voice": DEFAULT_VOICE_OPENAI,
               "input": text, 
               "response_format": response_format}
    
    async with aiohttp.ClientSession() as sess:
        async with sess.post(OPENAI_TTS_URL, json=payload, headers=headers) as r:
            if r.status != 200:
                body = await r.text()
                raise RuntimeError(f"OpenAI TTS failed: {r.status} — {body}\nSDK error: {locals().get('sdk_exc')}")
            
            return await r.read()
        
async def transcribe_wav(wav_bytes: bytes,
                         *,
                         client: Optional[AsyncOpenAI] = None,) -> str:
    if not wav_bytes:
        raise ValueError("Пустые аудио-данные для транскрипции.")
    
    client = client or get_services().openai_tech()
    file_tuple = ("audio.wav", wav_bytes)

    async def _do_asr():
        return await client.audio.transcriptions.create(model=ASR_MODEL, 
                                                        file=file_tuple,
                                                        response_format="json",
                                                        temperature=0,)
    try:
        resp = await asyncio.wait_for(_do_asr(), timeout=ASR_TIMEOUT)

    except asyncio.TimeoutError as e:
        await log_exception(e, message=None, note="asr_transcribe_timeout")
        raise TimeoutError("Распознавание превысило таймаут.")
    except Exception as e:
        await log_exception(e, message=None, note="asr_transcribe_generic")
        raise

    text = await extract_text_from_asr_response(resp)

    original_text = await normalize_text(text)
    
    return original_text

async def create_response(
        part: str,
        chat_id: int, 
        text: str | None,
        system_prompt: str, 
        start_prompt: str | None = None,
        openai_tech: Optional[AsyncOpenAI] = None,
        openai_conv: Optional[AsyncOpenAI] = None
    ) -> tuple[str, int]:

    services = get_services()

    if not settings.is_openai_enabled():
        if part != TECHNICAL:
            return "Mock conversational response", 0
        else:
            return "Mock correction\n---\nMock explanation", 0

    if part != TECHNICAL:
        messages = await build_messages(chat_id=chat_id, 
                                        system_prompt=system_prompt, 
                                        new_user_message=text if not start_prompt else None, 
                                        cold_start_fallback=start_prompt)
        model = MODEL_CONVERSATIONAL_OPENAI
        client = openai_conv or services.openai_conv()
        temp: float = 0.7
        max_tokens = CONVERSATIONAL_TOKENS

    else: 
        messages = await build_technical_messages(chat_id=chat_id, 
                                                  system_prompt=system_prompt, 
                                                  user_message=text)
        model = MODEL_TECHNICAL_OPENNAI
        client = openai_tech or services.openai_tech()
        temp: float = 0.2
        max_tokens = CORRECTIVE_TOKENS

    if client is None:
        need = "openai_conv" if part != TECHNICAL else "openai_tech"
        raise RuntimeError(f"OpenAI client '{need}' not provided to create_response()")

    kwargs: ChatKwargs = {"model": model, 
                          "messages": messages, 
                          "temperature": temp,
                          "max_tokens": max_tokens}
    
    if part == TECHNICAL:
        kwargs["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "tutor_response",
                "strict": True,
                "schema": TECHNICAL_JSON_SCHEMA,
            },
        }
    
    response: ChatCompletion = await client.chat.completions.create(**kwargs)

    usage: CompletionUsage = getattr(response, "usage", None)
    total = int(getattr(usage, "total_tokens", 0) or 0)

    if usage:
        bg_add_token_usage_existing(user_id=chat_id,
                                    prompt_tokens=usage.prompt_tokens,
                                    completion_tokens=usage.completion_tokens,
                                    total_tokens=usage.total_tokens)

    if part != TECHNICAL:
        answer = response.choices[0].message.content
        user_text = (text if not start_prompt else start_prompt)

        if user_text and answer:
            asyncio.create_task(store_pair_task(chat_id, user_text, answer))

        return answer, total

    raw = response.choices[0].message.content or "{}"

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return raw

    original_text = text or ""
    corrected_text = data.get("corrected_text", "")
    has_errors = data.get("has_errors_or_translation", False)
    lang = data.get("original_language", "en")

    expl_tokens = 0 

    if not has_errors:
        correction_block = GOOD_VOICE_TXT["correction"]
        explanation_block = GOOD_VOICE_TXT["explanation"]
    else:
        if lang.startswith("en"):
            correction_block = make_html_diff(original_text, corrected_text)
        else:
            correction_block = f"<b>{corrected_text}</b>"

        explanation_block, expl_tokens = await generate_explanation_ru(client=client,
                                                                       chat_id=chat_id,
                                                                       original_text=original_text,
                                                                       corrected_text=corrected_text)

    answer = f"{correction_block}\n---\n{explanation_block}"

    return answer, (total + expl_tokens)
