"""Embedding service — supports both real (OpenAI-compatible) and mock mode.

Mock mode generates deterministic vectors from content hashes. This lets us
run the full pipeline locally without needing an embedding API server.
"""

from __future__ import annotations

import hashlib

import structlog
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from src.config import settings

logger = structlog.get_logger()


class MockEmbeddingService:
    """Generates deterministic fake embeddings from content hash.

    Same text always produces the same vector, which is useful for testing
    idempotency and dedup logic without hitting a real API.
    """

    def __init__(self, dimensions: int | None = None):
        self.dimensions = dimensions or settings.embedding_dimensions

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_to_vector(text) for text in texts]

    async def embed_single(self, text: str) -> list[float]:
        return self._hash_to_vector(text)

    def _hash_to_vector(self, text: str) -> list[float]:
        h = hashlib.sha256(text.encode()).digest()
        extended = h * (self.dimensions // len(h) + 1)
        vector = [(extended[i] / 127.5) - 1.0 for i in range(self.dimensions)]
        # Normalize to unit vector
        magnitude = sum(v * v for v in vector) ** 0.5
        if magnitude > 0:
            vector = [v / magnitude for v in vector]
        return vector


class EmbeddingService:
    """Real embedding service using OpenAI-compatible API.

    Handles batching (to minimize round-trips) and retries (for transient failures).
    """

    def __init__(
        self,
        api_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        dimensions: int | None = None,
        batch_size: int = 64,
    ):
        self.model = model or settings.embedding_model
        self.dimensions = dimensions or settings.embedding_dimensions
        self.batch_size = batch_size
        self._client = AsyncOpenAI(
            base_url=api_url or settings.embedding_api_url,
            api_key=api_key or settings.embedding_api_key,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts. Automatically splits into sub-batches."""
        all_embeddings: list[list[float]] = []

        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            response = await self._client.embeddings.create(
                input=batch,
                model=self.model,
            )
            all_embeddings.extend([item.embedding for item in response.data])

        return all_embeddings

    async def embed_single(self, text: str) -> list[float]:
        results = await self.embed_texts([text])
        return results[0]


def create_embedding_service() -> MockEmbeddingService | EmbeddingService:
    """Pick mock or real based on config."""
    if settings.embedding_provider == "mock":
        logger.info("using_mock_embeddings")
        return MockEmbeddingService()
    return EmbeddingService()
