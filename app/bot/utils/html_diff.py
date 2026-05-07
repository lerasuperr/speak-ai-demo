import difflib
import re

def _normalize_quotes(text: str) -> str:
    return (
        text.replace("’", "'")
            .replace("‘", "'")
            .replace("“", '"')
            .replace("”", '"')
    )

_TOKEN_RE = re.compile(
    r"[A-Za-z]+(?:['’][A-Za-z]+)?|\d+|[^\w\s]",
    re.UNICODE,
)

def _tokenize(text: str) -> list[str]:
    text = _normalize_quotes(text)
    return _TOKEN_RE.findall(text)

def _strip_tags(s: str) -> str:
    return re.sub(r"</?[^>]+>", "", s)

def _is_punct_token(token: str) -> bool:
    return len(token) == 1 and token in ".,?!:;'\"()[]{}"

def _is_punct(chunk: str) -> bool:
    clean = _strip_tags(chunk).strip()
    return len(clean) == 1 and clean in ".,?!:;'\"()[]{}"

def make_html_diff(original: str, corrected: str) -> str:
    orig_tokens = _tokenize(original)
    corr_tokens = _tokenize(corrected)

    sm = difflib.SequenceMatcher(a=orig_tokens, b=corr_tokens)
    out: list[str] = []

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            out.extend(orig_tokens[i1:i2])

        elif tag == "replace":
            old_tokens = orig_tokens[i1:i2]
            new_tokens = corr_tokens[j1:j2]
            old = " ".join(old_tokens)
            new = " ".join(new_tokens)

            if all(_is_punct_token(t) for t in new_tokens) and not all(_is_punct_token(t) for t in old_tokens):
                out.append(f"<s>{old}</s>")
                out.extend(new_tokens)
                continue

            if old == new:
                out.append(old)
            else:
                out.append(f"<s>{old}</s> <b>{new}</b>")

        elif tag == "delete":
            old = " ".join(orig_tokens[i1:i2])
            out.append(f"<s>{old}</s>")

        elif tag == "insert":
            new_tokens = corr_tokens[j1:j2]
            if len(new_tokens) == 1 and _is_punct_token(new_tokens[0]):
                out.append(new_tokens[0])
            else:
                new = " ".join(new_tokens)
                out.append(f"<b>{new}</b>")

    result_parts: list[str] = []
    for chunk in out:
        if not result_parts:
            result_parts.append(chunk)
        else:
            if _is_punct(chunk):
                result_parts[-1] = result_parts[-1] + chunk
            else:
                result_parts.append(" " + chunk)

    result = "".join(result_parts)
    result = re.sub(r"\s+([.,?!:;])", r"\1", result)

    return result
