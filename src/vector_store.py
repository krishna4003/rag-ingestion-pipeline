"""Vector store — Qdrant for production, in-memory mock for local dev."""

from __future__ import annotations

import structlog
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from src.config import settings
from src.models import Chunk

logger = structlog.get_logger()


class MockVectorStore:
    """In-memory vector store for local testing without Qdrant running."""

    def __init__(self):
        self._collections: dict[str, list[dict]] = {}

    async def ensure_collection(self, collection_name: str) -> None:
        if collection_name not in self._collections:
            self._collections[collection_name] = []
            logger.info("mock_collection_created", name=collection_name)

    async def upsert_chunks(
        self,
        collection_name: str,
        chunks: list[Chunk],
        embeddings: list[list[float]],
    ) -> int:
        if not chunks:
            return 0
        self._collections.setdefault(collection_name, [])
        for chunk in chunks:
            self._collections[collection_name].append(
                {"chunk_id": chunk.chunk_id, "content": chunk.content}
            )
        logger.info("mock_chunks_stored", collection=collection_name, count=len(chunks))
        return len(chunks)

    async def delete_document(
        self, collection_name: str, document_id: str, tenant_id: str
    ) -> None:
        logger.info("mock_document_deleted", document_id=document_id)

    async def close(self) -> None:
        pass


class VectorStore:
    """Qdrant vector store for production use."""

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        api_key: str | None = None,
    ):
        self._client = AsyncQdrantClient(
            host=host or settings.qdrant_host,
            port=port or settings.qdrant_port,
            api_key=api_key or settings.qdrant_api_key or None,
        )

    async def ensure_collection(self, collection_name: str) -> None:
        collections = await self._client.get_collections()
        existing = [c.name for c in collections.collections]

        if collection_name not in existing:
            await self._client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=settings.embedding_dimensions,
                    distance=Distance.COSINE,
                ),
            )
            logger.info("collection_created", name=collection_name)

    async def upsert_chunks(
        self,
        collection_name: str,
        chunks: list[Chunk],
        embeddings: list[list[float]],
    ) -> int:
        if not chunks or not embeddings:
            return 0

        points = []
        for chunk, embedding in zip(chunks, embeddings):
            payload = {
                "document_id": chunk.document_id,
                "tenant_id": chunk.tenant_id,
                "collection_id": chunk.collection_id,
                "content": chunk.content,
                "chunk_type": chunk.chunk_type.value,
                "chunk_index": chunk.chunk_index,
                "page_number": chunk.page_number,
                "token_count": chunk.token_count,
                "section_heading": chunk.section_heading,
                "metadata": chunk.metadata,
            }
            points.append(
                PointStruct(id=chunk.chunk_id, vector=embedding, payload=payload)
            )

        await self._client.upsert(collection_name=collection_name, points=points)
        logger.info("chunks_upserted", collection=collection_name, count=len(points))
        return len(points)

    async def delete_document(
        self, collection_name: str, document_id: str, tenant_id: str
    ) -> None:
        await self._client.delete(
            collection_name=collection_name,
            points_selector=Filter(
                must=[
                    FieldCondition(key="document_id", match=MatchValue(value=document_id)),
                    FieldCondition(key="tenant_id", match=MatchValue(value=tenant_id)),
                ]
            ),
        )
        logger.info("document_deleted", collection=collection_name, document_id=document_id)

    async def close(self) -> None:
        await self._client.close()


def create_vector_store() -> MockVectorStore | VectorStore:
    """Pick mock or real Qdrant based on config."""
    if settings.vector_store_provider == "mock":
        logger.info("using_mock_vector_store")
        return MockVectorStore()
    return VectorStore()
