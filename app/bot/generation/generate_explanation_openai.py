from openai import AsyncOpenAI
from openai.types.chat.chat_completion import ChatCompletion
from openai.types.completion_usage import CompletionUsage

from app.bot.generation.const import EXPLANATION_TOKENS, MODEL_TECHNICAL_OPENNAI
from app.bot.prompts.technical_prompt import EXPLANATION_PROMPT
from app.bot.utils.sheets.report_sheet import bg_add_token_usage_existing
from app.config.settings import is_openai_enabled


async def generate_explanation_ru(client: AsyncOpenAI,
                                  chat_id: int,
                                  original_text: str,
                                  corrected_text: str) -> tuple[str, int]:
    
    if not is_openai_enabled():
        return "Mock explanation", 0
    
    messages = [
        {"role": "system", "content": EXPLANATION_PROMPT},
        {
            "role": "user",
            "content": (
                f"ORIGINAL: {original_text}\n"
                f"CORRECTED: {corrected_text}\n\n"
            ),
        },
    ]

    response: ChatCompletion = await client.chat.completions.create(model=MODEL_TECHNICAL_OPENNAI,
                                                                    messages=messages,
                                                                    temperature=0.1,
                                                                    max_tokens=EXPLANATION_TOKENS)

    text = response.choices[0].message.content or ""
    usage: CompletionUsage = getattr(response, "usage", None)
    total = int(getattr(usage, "total_tokens", 0) or 0)

    if usage:
        bg_add_token_usage_existing(user_id=chat_id,
                                    prompt_tokens=usage.prompt_tokens,
                                    completion_tokens=usage.completion_tokens,
                                    total_tokens=usage.total_tokens)
        
    return text.strip(), total
