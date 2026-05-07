import os
import asyncio
from pathlib import Path
import tempfile

from aiogram.types import Message, BufferedInputFile, FSInputFile
from aiogram.exceptions import TelegramBadRequest

from app.bot.database.default import ALLOWED_VOICES, DEFAULT_VOICE
from app.bot.database.session import async_session
from app.bot.generation.generator_TTS_google import synthesize_ogg_opus_en
from app.bot.generation.generators_openai import tts_request_via_sdk
from app.bot.helpers.housekeeping import register_and_attach_kb
from app.bot.utils.ffmpeg_available import ffmpeg_available
from app.bot.utils.errors import log_exception
from app.bot.utils.provider import map_gender_equivalent_for_openai, pick_provider
from app.config.settings import is_tts_enabled

MEMORY_THRESHOLD = 4 * 1024 * 1024 

VOICE_MESSAGES_FORBIDDEN_TXT = "<em>Для доступа ко всем функциям бота, пожалуйста, разрешите отправку голосовых сообщений в настройках конфиденциальности.</em>"

async def convert_to_ogg_opus(input_bytes: bytes) -> bytes:
    if not ffmpeg_available():
        raise RuntimeError("ffmpeg не найден.")
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-i", "pipe:0",
        "-ac", "1", "-ar", "48000",
        "-c:a", "libopus",
        "-f", "ogg",
        "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await proc.communicate(input=input_bytes)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed ({proc.returncode}): {stderr.decode(errors='ignore')}")
    return stdout

async def convert_pcm16le_to_ogg_opus(pcm_bytes: bytes, in_rate: int = 24000) -> bytes:
    if not ffmpeg_available():
        raise RuntimeError("ffmpeg не найден.")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error",
           "-f", "s16le", "-ar", str(in_rate), "-ac", "1",
           "-i", "pipe:0",
           "-ac", "1", "-ar", "48000",
           "-c:a", "libopus", "-f", "ogg",
           "pipe:1",]
    proc = await asyncio.create_subprocess_exec(*cmd,
                                                stdin=asyncio.subprocess.PIPE,
                                                stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.PIPE)
    stdout, stderr = await proc.communicate(input=pcm_bytes)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed ({proc.returncode}): {stderr.decode(errors='ignore')}")
    return stdout

def looks_like_ogg_opus(b: bytes) -> bool:
    return bool(b and (b.startswith(b"OggS") or b[:64].find(b"OpusHead") != -1)) 

async def send_media(message: Message,
                     data_bytes: bytes,
                     text_for_tts: str,
                     *,
                     kind: str,                     # 'voice' или 'audio'
                     small_filename: str,           # имя файла для BufferedInputFile
                     tmp_suffix: str,               # расширение для временного файла
                     session_factory=async_session):
    sent = None
    try:
        if len(data_bytes) <= MEMORY_THRESHOLD:
                if kind == 'voice':
                    file_input = BufferedInputFile(file=data_bytes, filename=small_filename)
                    sent = await message.answer_voice(voice=file_input)
                else:
                    file_input = BufferedInputFile(file=data_bytes, filename=small_filename)
                    sent = await message.answer_audio(audio=file_input)
        else:
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=tmp_suffix)
            try:
                tmp.write(data_bytes)
                tmp.close()

                if kind == 'voice':
                    sent = await message.answer_voice(voice=FSInputFile(tmp.name))
                else:
                    sent = await message.answer_audio(audio=FSInputFile(tmp.name))
            finally:
                try:
                    os.remove(tmp.name)
                except Exception:
                    pass
    except TelegramBadRequest as e:
        if "VOICE_MESSAGES_FORBIDDEN" in str(e):
            sent = await message.answer(VOICE_MESSAGES_FORBIDDEN_TXT, parse_mode='html')
            await log_exception(e, message.message_id, message.chat.id, "Голосовые запрещены")
        else:
            raise

    if sent is not None:
        asyncio.create_task(register_and_attach_kb(sent, text_for_tts, session_factory))
    # return

async def prepare_tts_payload(message_id: int, 
                              chat_id: int,
                              text: str, 
                              voice: str,
                              pace: str = "mid",
                              ai: str | None = None
                              ) -> tuple[str, bytes, str, str]:
    if not is_tts_enabled():
        mock_path = Path("app/bot/assets/start_voice.ogg")
        return ("voice", mock_path.read_bytes(), ".ogg", "voice.ogg")
    
    try:
        provider = pick_provider(ai)
        
        if provider == "gemini":
            g_voice = (voice or "").lower()
            if g_voice not in ALLOWED_VOICES:
                g_voice = DEFAULT_VOICE
            pace = (pace or "mid").lower()
            if pace not in {"slow", "mid", "fast"}:
                pace = "mid"
            try:
                audio_bytes = await synthesize_ogg_opus_en(text=text,
                                                           speed=pace,
                                                           voice_name=g_voice,)
            except Exception as e:
                await log_exception(e, message_id, chat_id, "gemini_tts_generate")
                provider = "openai"
            else:
                return ("voice", audio_bytes, ".ogg", "voice.ogg")
        
        if provider == "openai":
            o_voice = map_gender_equivalent_for_openai(voice)
            try:
                audio_bytes = await tts_request_via_sdk(text, o_voice)
            except Exception as e:
                await log_exception(e, message_id, chat_id, "openai_tts_generate")
                raise

            if looks_like_ogg_opus(audio_bytes):
                return ("voice", audio_bytes, ".ogg", "voice.ogg")

            ogg = None
            if ffmpeg_available():
                try: 
                    ogg = await convert_to_ogg_opus(audio_bytes)
                except Exception as e:
                    await log_exception(e, message_id, chat_id, "openai_to_ogg_convert")

            if ogg is not None and looks_like_ogg_opus(ogg):
                return ("voice", ogg, ".ogg", "voice.ogg")

            return ("audio", audio_bytes, ".mp3", "reply.mp3")
            
    except Exception as e:
        await log_exception(e, message_id, chat_id, "_prepare_tts_payload")