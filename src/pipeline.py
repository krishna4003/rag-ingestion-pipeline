"""Core ingestion pipeline — orchestrates the full parse → chunk → embed → store flow."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

import structlog
import xxhash

from src.chunking import SemanticChunker
from src.config import settings
from src.embeddings import create_embedding_service
from src.models import IngestResult, IngestStatus
from src.parsers.registry import ParserRegistry
from src.vector_store import create_vector_store

logger = structlog.get_logger()


class IngestionPipeline:
    """Main pipeline class. Ties together parsing, chunking, embedding, and storage.

    Concurrency is bounded by a semaphore to avoid blowing up the embedding API
    or Qdrant when we get a burst of uploads.
    """

    def __init__(
        self,
        parser_registry: ParserRegistry | None = None,
        chunker: SemanticChunker | None = None,
        embedding_service=None,
        vector_store=None,
    ):
        self.parser_registry = parser_registry or ParserRegistry()
        self.chunker = chunker or SemanticChunker()
        self.embedding_service = embedding_service or create_embedding_service()
        self.vector_store = vector_store or create_vector_store()
        self._semaphore = asyncio.Semaphore(settings.max_concurrent_ingestions)

    async def ingest(
        self,
        file_bytes: bytes,
        filename: str,
        document_id: str,
        tenant_id: str,
        collection_id: str,
        document_type: str | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> IngestResult:
        """Run a document through the full ingestion pipeline.

        Takes raw parser output (JSON bytes), figures out which parser produced it,
        chunks the content, embeds it, and stores in Qdrant. Returns status + metrics.
        """
        async with self._semaphore:
            start_time = time.perf_counter()
            content_hash = xxhash.xxh64(file_bytes).hexdigest()

            log = logger.bind(
                document_id=document_id,
                tenant_id=tenant_id,
                filename=filename,
            )

            try:
                log.info("ingestion_started")

                # Parse the JSON into structured elements
                parser_output = self._decode_input(file_bytes)
                elements = self.parser_registry.detect_and_parse(parser_output)
                log.info("parsing_complete", element_count=len(elements))

                if not elements:
                    return IngestResult(
                        document_id=document_id,
                        status=IngestStatus.SUCCESS,
                        chunks_created=0,
                        content_hash=content_hash,
                        processing_time_ms=self._elapsed_ms(start_time),
                    )

                # Chunk the elements
                chunks = self.chunker.chunk(
                    elements=elements,
                    document_id=document_id,
                    tenant_id=tenant_id,
                    collection_id=collection_id,
                )
                log.info("chunking_complete", chunk_count=len(chunks))

                # Attach metadata to each chunk
                for chunk in chunks:
                    chunk.metadata.update(
                        {
                            "filename": filename,
                            "document_type": document_type or "",
                            "tags": tags or [],
                            "content_hash": content_hash,
                            **(metadata or {}),
                        }
                    )

                # Generate embeddings
                texts = [chunk.content for chunk in chunks]
                embeddings = await self.embedding_service.embed_texts(texts)
                log.info("embeddings_complete", count=len(embeddings))

                # Store in Qdrant (delete old chunks first for idempotency)
                collection_name = f"{tenant_id}_{collection_id}"
                await self.vector_store.ensure_collection(collection_name)
                await self.vector_store.delete_document(
                    collection_name=collection_name,
                    document_id=document_id,
                    tenant_id=tenant_id,
                )
                upserted = await self.vector_store.upsert_chunks(
                    collection_name=collection_name,
                    chunks=chunks,
                    embeddings=embeddings,
                )
                log.info("storage_complete", upserted=upserted)

                return IngestResult(
                    document_id=document_id,
                    status=IngestStatus.SUCCESS,
                    chunks_created=upserted,
                    content_hash=content_hash,
                    processing_time_ms=self._elapsed_ms(start_time),
                )

            except ValueError as e:
                log.warning("ingestion_failed_validation", error=str(e))
                return IngestResult(
                    document_id=document_id,
                    status=IngestStatus.FAILED,
                    error_message=str(e),
                    content_hash=content_hash,
                    processing_time_ms=self._elapsed_ms(start_time),
                )
            except Exception as e:
                log.error("ingestion_failed", error=str(e), exc_info=True)
                return IngestResult(
                    document_id=document_id,
                    status=IngestStatus.FAILED,
                    error_message=f"Internal error: {type(e).__name__}: {str(e)}",
                    content_hash=content_hash,
                    processing_time_ms=self._elapsed_ms(start_time),
                )

    def _decode_input(self, file_bytes: bytes) -> dict[str, Any]:
        """Parse raw bytes as JSON. Raises ValueError if it's not valid JSON."""
        try:
            return json.loads(file_bytes)
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise ValueError(
                f"Input is not valid JSON. Expected parser output from ADI or Docling. Error: {e}"
            )

    def _elapsed_ms(self, start: float) -> float:
        return round((time.perf_counter() - start) * 1000, 2)
