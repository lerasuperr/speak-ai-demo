async def extract_text_from_asr_response(resp) -> str:
    text = getattr(resp, "text", None)
    if text is None:
        try:
            if hasattr(resp, "model_dump"):
                data = resp.model_dump()
            elif isinstance(resp, dict):
                data = resp
            else:
                data = dict(resp)
            text = data.get("text")
        except Exception:
            text = str(resp) if not hasattr(resp, "text") else None
    if not text:
        raise RuntimeError("ASR не вернул текст транскрипции.")
    return text