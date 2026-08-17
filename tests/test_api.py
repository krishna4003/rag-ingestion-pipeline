"""Tests for API endpoints."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.api import app
from src.models import IngestResult, IngestStatus


class TestAPIEndpoints:
    """Tests for the FastAPI endpoints."""

    @pytest.fixture
    def mock_pipeline(self):
        """Mock the global pipeline."""
        mock = AsyncMock()
        mock.ingest = AsyncMock(
            return_value=IngestResult(
                document_id="doc-001",
                status=IngestStatus.SUCCESS,
                chunks_created=5,
                content_hash="abc123",
                processing_time_ms=150.0,
            )
        )
        mock.vector_store = AsyncMock()
        mock.vector_store.close = AsyncMock()
        return mock

    @pytest.mark.asyncio
    async def test_health_check(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_ingest_endpoint(self, mock_pipeline, azure_adi_sample):
        with patch("src.api.pipeline", mock_pipeline):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                file_content = json.dumps(azure_adi_sample).encode()
                response = await client.post(
                    "/ingest",
                    files={"file": ("test.json", file_content, "application/json")},
                    data={
                        "document_id": "doc-001",
                        "tenant_id": "tenant-1",
                        "collection_id": "insurance",
                        "tags": "insurance,2024",
                    },
                )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["chunks_created"] == 5

    @pytest.mark.asyncio
    async def test_ingest_json_endpoint(self, mock_pipeline, azure_adi_sample):
        with patch("src.api.pipeline", mock_pipeline):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/ingest/json",
                    data={
                        "document_id": "doc-001",
                        "tenant_id": "tenant-1",
                        "collection_id": "insurance",
                        "parser_output": json.dumps(azure_adi_sample),
                    },
                )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_ingest_pipeline_not_initialized(self):
        with patch("src.api.pipeline", None):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/ingest",
                    files={"file": ("test.json", b"{}", "application/json")},
                    data={
                        "document_id": "doc-001",
                        "tenant_id": "tenant-1",
                        "collection_id": "col1",
                    },
                )

        assert response.status_code == 503
