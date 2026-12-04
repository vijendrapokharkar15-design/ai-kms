"""Token counting with tiktoken, falling back to an estimate if the tokenizer can't load."""

from functools import lru_cache


@lru_cache
def _encoder():
    try:
        import tiktoken
        return tiktoken.get_encoding("o200k_base")  # the tokenizer used by gpt-4o and gpt-4o-mini
    except Exception:  # offline, or the encoding file could not be downloaded
        return None


def count_tokens(text: str) -> int:
    enc = _encoder()
    if enc is not None:
        return len(enc.encode(text))
    return max(1, round(len(text) / 4))  # rough rule of thumb for English text


def exact_counting() -> bool:
    return _encoder() is not None
