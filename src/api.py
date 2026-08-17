"""FastAPI app — exposes ingestion endpoints."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from src.config import settings
from src.models import IngestResult, IngestStatus
from src.pipeline import IngestionPipeline

logger = structlog.get_logger()

pipeline: IngestionPipeline | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global pipeline
    pipeline = IngestionPipeline()
    logger.info("pipeline_initialized")
    yield
    if pipeline and pipeline.vector_store:
        await pipeline.vector_store.close()
    logger.info("pipeline_shutdown")


app = FastAPI(
    title="RAG Ingestion Pipeline",
    description="Document ingestion for enterprise RAG systems",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "healthy", "service": settings.app_name}


@app.post("/ingest", response_model=IngestResult)
async def ingest_document(
    file: UploadFile = File(..., description="Parser output JSON file"),
    document_id: str = Form(...),
    tenant_id: str = Form(...),
    collection_id: str = Form(...),
    document_type: str = Form(None),
    tags: str = Form(""),
    metadata: str = Form("{}"),
) -> IngestResult:
    """Ingest a parser output file (ADI or Docling JSON)."""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    file_bytes = await file.read()
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds max size of {settings.max_file_size_mb}MB",
        )

    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
    try:
        meta_dict: dict[str, Any] = json.loads(metadata) if metadata and metadata != "{}" else {}
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid metadata JSON")

    result = await pipeline.ingest(
        file_bytes=file_bytes,
        filename=file.filename or "unknown",
        document_id=document_id,
        tenant_id=tenant_id,
        collection_id=collection_id,
        document_type=document_type,
        tags=tag_list,
        metadata=meta_dict,
    )

    if result.status == IngestStatus.FAILED:
        return JSONResponse(status_code=422, content=result.model_dump(mode="json"))

    return result


@app.post("/ingest/json", response_model=IngestResult)
async def ingest_document_json(
    document_id: str = Form(...),
    tenant_id: str = Form(...),
    collection_id: str = Form(...),
    parser_output: str = Form(..., description="Raw JSON string of parser output"),
    document_type: str = Form(None),
    tags: str = Form(""),
    metadata: str = Form("{}"),
) -> IngestResult:
    """Alternative endpoint — accepts parser JSON as a form field instead of file upload."""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    file_bytes = parser_output.encode("utf-8")
    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []

    try:
        meta_dict = json.loads(metadata) if metadata and metadata != "{}" else {}
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid metadata JSON")

    result = await pipeline.ingest(
        file_bytes=file_bytes,
        filename="inline_input.json",
        document_id=document_id,
        tenant_id=tenant_id,
        collection_id=collection_id,
        document_type=document_type,
        tags=tag_list,
        metadata=meta_dict,
    )

    if result.status == IngestStatus.FAILED:
        return JSONResponse(status_code=422, content=result.model_dump(mode="json"))

    return result
