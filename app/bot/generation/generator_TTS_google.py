import os
os.environ["GRPC_DNS_RESOLVER"] = "native"  
os.environ["GRPC_VERBOSITY"] = "ERROR" 

from google.cloud import texttospeech
from google.cloud.texttospeech_v1.services.text_to_speech import TextToSpeechAsyncClient

from app.bot.database.default import ALLOWED_VOICES, DEFAULT_VOICE
from app.bot.generation.const import DEFAULT_SAMPLE_RATE, LANGUAGE_CODE, MODEL_NAME, SPEED_PROMPTS

tts_client: TextToSpeechAsyncClient | None = None

async def synthesize_ogg_opus_en(text: str,
                                 *,
                                 speed: str = "mid",
                                 voice_name: str = DEFAULT_VOICE,
                                 sample_rate_hz: int | None = DEFAULT_SAMPLE_RATE,) -> bytes:
    global tts_client
    if tts_client is None:
        tts_client = TextToSpeechAsyncClient()

    speed = (speed or "mid").lower()
    if speed not in SPEED_PROMPTS:
        speed = "mid"

    voice_name = (voice_name or DEFAULT_VOICE).lower()
    if voice_name not in ALLOWED_VOICES:
        voice_name = DEFAULT_VOICE

    synthesis_input = texttospeech.SynthesisInput(text=text,
                                                  prompt=SPEED_PROMPTS[speed],)

    voice = texttospeech.VoiceSelectionParams(language_code=LANGUAGE_CODE,
                                              model_name=MODEL_NAME,
                                              name=voice_name,)

    cfg_kwargs = dict(audio_encoding=texttospeech.AudioEncoding.OGG_OPUS)

    if sample_rate_hz:
        cfg_kwargs["sample_rate_hertz"] = sample_rate_hz

    audio_config = texttospeech.AudioConfig(**cfg_kwargs)

    resp = await tts_client.synthesize_speech(input=synthesis_input, 
                                              voice=voice, 
                                              audio_config=audio_config)
    
    return resp.audio_content
