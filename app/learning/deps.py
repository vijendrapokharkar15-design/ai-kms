"""FastAPI dependencies for learning. Tests override get_classifier with a fake."""

from functools import lru_cache

from app.config import get_settings
from app.learning.capture import LLMErrorClassifier


@lru_cache
def _classifier() -> LLMErrorClassifier:
    from openai import OpenAI
    return LLMErrorClassifier(OpenAI(api_key=get_settings().openai_api_key))


def get_classifier():
    return _classifier()
