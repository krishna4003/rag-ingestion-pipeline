"""Domain models."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ChunkType(str, Enum):
    TEXT = "text"
    TABLE = "table"
    FIGURE_CAPTION = "figure_caption"
    SECTION_HEADING = "section_heading"


class IngestStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


class Chunk(BaseModel):
    """A single chunk ready for embedding and storage."""

    chunk_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str
    tenant_id: str
    collection_id: str
    content: str
    chunk_type: ChunkType
    chunk_index: int
    page_number: int | None = None
    token_count: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
    section_heading: str | None = None
    parent_heading: str | None = None


class IngestRequest(BaseModel):
    """Request model (used for validation)."""

    document_id: str
    tenant_id: str
    collection_id: str
    document_type: str | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestResult(BaseModel):
    """What the pipeline returns after processing a document."""

    document_id: str
    status: IngestStatus
    chunks_created: int = 0
    error_message: str | None = None
    processing_time_ms: float = 0.0
    content_hash: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
