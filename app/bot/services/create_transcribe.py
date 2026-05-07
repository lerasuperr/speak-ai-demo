from __future__ import annotations

import os
import io
import asyncio
import tempfile
from aiogram.types import Message

from app.bot.utils.ffmpeg_available import ffmpeg_available

MAX_AUDIO_BYTES = 40 * 1024 * 1024 
MAX_DURATION_SEC = 4 * 60 
FFMPEG_SAMPLE_RATE = 16000
DOWNLOAD_TIMEOUT = 60
FFMPEG_TIMEOUT = 120

async def download_voice_bytes(message: Message) -> bytes:
    if not message.voice:
        raise ValueError("Сообщение не содержит voice.")

    if message.voice.duration and message.voice.duration > MAX_DURATION_SEC:
        raise ValueError(f"Аудио слишком длинное (> {MAX_DURATION_SEC} сек).")
    
    async def _do_download() -> bytes:
        file_info = await message.bot.get_file(message.voice.file_id)
        buf = io.BytesIO()
        await message.bot.download(file_info, buf)
        return buf.getvalue()
    
    return await asyncio.wait_for(_do_download(), timeout=DOWNLOAD_TIMEOUT)

async def opus_ogg_to_wav_bytes(input_bytes: bytes) -> bytes:
    
    if len(input_bytes) > MAX_AUDIO_BYTES:
        raise ValueError("Аудио слишком большое по размеру.")
    
    ffmpeg_available()

    with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as ogg_f:
        ogg_path = ogg_f.name
        ogg_f.write(input_bytes)
        wav_path = ogg_path.replace(".ogg", ".wav")

    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
            "-vn", "-sn", "-dn",
            "-i", ogg_path,
            "-ac", "1",
            "-ar", str(FFMPEG_SAMPLE_RATE),
            wav_path,]
    
    proc = await asyncio.create_subprocess_exec(*cmd, 
                                                stdout=asyncio.subprocess.PIPE, 
                                                stderr=asyncio.subprocess.PIPE)
    try:
        await asyncio.wait_for(proc.communicate(), timeout=FFMPEG_TIMEOUT)
    except asyncio.TimeoutError:
        proc.kill()
        raise TimeoutError("ffmpeg превысил таймаут конвертации.")
    
    if proc.returncode != 0:
        try:
            with open(wav_path, "rb") as _:
                pass
        except FileNotFoundError:
            stderr = (await proc.stderr.read()).decode("utf-8", "ignore") if proc.stderr else ""
            raise RuntimeError(f"ffmpeg ошибка конвертации: {stderr}")
    try:
        with open(wav_path, "rb") as f:
            wav_bytes = f.read()
    finally:
        for p in (ogg_path, wav_path):
            try:
                os.remove(p)
            except FileNotFoundError:
                pass

    if not wav_bytes:
        raise RuntimeError("Ошибка: пустой результат WAV после конвертации.")

    return wav_bytes

