"""Embedding providers. Code depends on the small Embedder interface, so tests can use a fake."""

from typing import Protocol

from app.config import get_settings


class Embedder(Protocol):
    model: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OpenAIEmbedder:
    def __init__(self, client=None, model: str | None = None, batch_size: int = 100):
        settings = get_settings()
        if client is None:
            from openai import OpenAI
            client = OpenAI(api_key=settings.openai_api_key)
        self.client = client
        self.model = model or settings.openai_embedding_model
        self.batch_size = batch_size

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            batch = [t.replace("\n", " ") for t in texts[i:i + self.batch_size]]
            response = self.client.embeddings.create(model=self.model, input=batch)
            vectors.extend(item.embedding for item in sorted(response.data, key=lambda d: d.index))
        return vectors


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0
