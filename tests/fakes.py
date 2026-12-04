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


# ---------- error classification ----------

from app.learning.capture import Classification  # noqa: E402

_PATTERNS = {
    "over_refusal": "Says the handbook does not cover a topic that it does cover.",
    "threshold_boundary": "Treats an inclusive limit as exclusive when the value equals the limit.",
    "date_arithmetic": "Forgets that late orders are treated as placed on the next working day.",
    "other": "Unclassified mistake.",
}


def fake_classifier(mistake) -> Classification:
    """Deterministic stand-in for the LLM classifier. Same pattern -> identical description."""
    if "not cover" in mistake.wrong_answer.lower():
        cat = "over_refusal"
    elif "vat" in mistake.question.lower() or "approve" in mistake.question.lower():
        cat = "threshold_boundary"
    elif "express" in mistake.question.lower():
        cat = "date_arithmetic"
    else:
        cat = "other"
    return Classification(category=cat, description=_PATTERNS[cat], root_cause=f"root cause for {cat}",
                          corrective_action="the right answer", preventive_action=f"prevent {cat}",
                          suggested_lesson_class="reusable_lesson")
