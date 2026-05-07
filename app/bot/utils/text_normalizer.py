import re

async def normalize_text(text: str) -> str:
    if not text:
        return text

    text = (
        text.replace("’", "'")
            .replace("‘", "'")
            .replace("“", '"')
            .replace("”", '"')
    )

    text = re.sub(
        r"\s*([\-.,])\s*([.,])\s*",
        " ",
        text
    )

    text = re.sub(
        r"(?<!\w)\s*[.,]\s*(?!\w)",
        " ",
        text
    )

    text = re.sub(r"\s+([.,?!:;])", r"\1", text)

    text = re.sub(r"([.,?!:;])(?=\w)", r"\1 ", text)

    text = re.sub(r"\s{2,}", " ", text)

    return text.strip()
