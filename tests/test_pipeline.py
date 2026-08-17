"""Tests for the ingestion pipeline with mocked external services."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock

import pytest

from src.models import IngestStatus
from src.pipeline import IngestionPipeline


class TestIngestionPipeline:
    """Integration tests for the pipeline with mocked embeddings and vector store."""

    @pytest.fixture
    def mock_embedding_service(self):
        """Mock embedding service that returns deterministic vectors."""
        service = AsyncMock()
        service.embed_texts = AsyncMock(
            side_effect=lambda texts: [[0.1] * 1536 for _ in texts]
        )
        return service

    @pytest.fixture
    def mock_vector_store(self):
        """Mock vector store."""
        store = AsyncMock()
        store.ensure_collection = AsyncMock()
        store.delete_document = AsyncMock()
        store.upsert_chunks = AsyncMock(side_effect=lambda **kwargs: len(kwargs.get("chunks", [])))
        return store

    @pytest.fixture
    def pipeline(self, mock_embedding_service, mock_vector_store):
        """Pipeline with mocked external dependencies."""
        return IngestionPipeline(
            embedding_service=mock_embedding_service,
            vector_store=mock_vector_store,
        )

    @pytest.mark.asyncio
    async def test_ingest_azure_adi_success(
        self, pipeline: IngestionPipeline, azure_adi_bytes: bytes
    ):
        result = await pipeline.ingest(
            file_bytes=azure_adi_bytes,
            filename="benefit_summary.json",
            document_id="doc-001",
            tenant_id="tenant-1",
            collection_id="insurance",
            document_type="benefit_book",
            tags=["insurance", "2024"],
            metadata={"source": "upload"},
        )

        assert result.status == IngestStatus.SUCCESS
        assert result.document_id == "doc-001"
        assert result.chunks_created > 0
        assert result.content_hash != ""
        assert result.processing_time_ms > 0

    @pytest.mark.asyncio
    async def test_ingest_docling_success(
        self, pipeline: IngestionPipeline, docling_bytes: bytes
    ):
        result = await pipeline.ingest(
            file_bytes=docling_bytes,
            filename="benefit_summary.json",
            document_id="doc-002",
            tenant_id="tenant-1",
            collection_id="insurance",
        )

        assert result.status == IngestStatus.SUCCESS
        assert result.chunks_created > 0

    @pytest.mark.asyncio
    async def test_ingest_invalid_json(self, pipeline: IngestionPipeline):
        result = await pipeline.ingest(
            file_bytes=b"not valid json",
            filename="bad_file.txt",
            document_id="doc-003",
            tenant_id="tenant-1",
            collection_id="test",
        )

        assert result.status == IngestStatus.FAILED
        assert "JSON" in result.error_message

    @pytest.mark.asyncio
    async def test_ingest_unknown_format(self, pipeline: IngestionPipeline):
        data = json.dumps({"unknown": "format"}).encode()

        result = await pipeline.ingest(
            file_bytes=data,
            filename="unknown.json",
            document_id="doc-004",
            tenant_id="tenant-1",
            collection_id="test",
        )

        assert result.status == IngestStatus.FAILED
        assert "No parser adapter" in result.error_message

    @pytest.mark.asyncio
    async def test_idempotent_reingestion(
        self, pipeline: IngestionPipeline, azure_adi_bytes: bytes
    ):
        """Re-ingesting the same document should delete old chunks first."""
        await pipeline.ingest(
            file_bytes=azure_adi_bytes,
            filename="doc.json",
            document_id="doc-005",
            tenant_id="tenant-1",
            collection_id="col1",
        )

        # Ingest again
        result = await pipeline.ingest(
            file_bytes=azure_adi_bytes,
            filename="doc.json",
            document_id="doc-005",
            tenant_id="tenant-1",
            collection_id="col1",
        )

        assert result.status == IngestStatus.SUCCESS
        # delete_document should have been called twice
        assert pipeline.vector_store.delete_document.call_count == 2

    @pytest.mark.asyncio
    async def test_content_hash_computed(
        self, pipeline: IngestionPipeline, azure_adi_bytes: bytes
    ):
        result = await pipeline.ingest(
            file_bytes=azure_adi_bytes,
            filename="doc.json",
            document_id="doc-006",
            tenant_id="tenant-1",
            collection_id="col1",
        )

        assert len(result.content_hash) > 0

    @pytest.mark.asyncio
    async def test_embedding_service_called_with_chunks(
        self, pipeline: IngestionPipeline, azure_adi_bytes: bytes
    ):
        await pipeline.ingest(
            file_bytes=azure_adi_bytes,
            filename="doc.json",
            document_id="doc-007",
            tenant_id="tenant-1",
            collection_id="col1",
        )

        # Verify embedding service was called
        pipeline.embedding_service.embed_texts.assert_called()
        call_args = pipeline.embedding_service.embed_texts.call_args
        texts = call_args[0][0]
        assert len(texts) > 0
        assert all(isinstance(t, str) for t in texts)
