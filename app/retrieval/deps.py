"""FastAPI dependencies for retrieval. Tests override get_embedder with a fake."""

from functools import lru_cache

from app.retrieval.embeddings import OpenAIEmbedder


@lru_cache
def _openai_embedder() -> OpenAIEmbedder:
    return OpenAIEmbedder()


def get_embedder():
    return _openai_embedder()
