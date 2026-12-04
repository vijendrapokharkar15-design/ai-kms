"""Offline stand-ins for OpenAI, so tests are fast, free and deterministic."""

import hashlib
import math
import re

from app.ingestion.conflicts import numbers

_WORD = re.compile(r"[a-z0-9£%]+")
_STOP = {"the", "a", "an", "of", "to", "and", "or", "in", "on", "for", "is", "are", "be", "must", "may",
         "by", "with", "at", "from", "this", "that", "it", "as", "your", "you", "per", "all", "any"}


class FakeEmbedder:
    """Hashed bag-of-words vectors: texts that share words get similar vectors."""

    model = "fake-embedding"
    dim = 1536

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            vec = [0.0] * self.dim
            for word in _WORD.findall(text.lower()):
                if word in _STOP:
                    continue
                word = word.rstrip("s") if len(word) > 3 else word  # crude plural folding
                index = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dim
                vec[index] += 1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


def fake_conflict_checker(older, newer) -> tuple[bool, str]:
    """Imitates the LLM check: same topic (the older section's heading words appear in the newer
    section) and the newer section states different numbers."""
    topic_words = {w.rstrip("s") for w in _WORD.findall(older.content["section"].lower()) if w not in _STOP}
    newer_text = (newer.content["section"] + " " + newer.content["body"]).lower()
    same_topic = any(w in newer_text for w in topic_words)
    new_nums, old_nums = numbers(newer.content["body"]), numbers(older.content["body"])
    if same_topic and new_nums and new_nums != old_nums:
        return True, f"numbers changed: {sorted(old_nums)} -> {sorted(new_nums)}"
    return False, "no changed values"
