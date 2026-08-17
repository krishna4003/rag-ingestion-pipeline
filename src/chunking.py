"""Semantic chunking — splits parsed elements into chunks for embedding.

Key rules:
- Tables are NEVER split (they're self-contained)
- Section headings get prepended to subsequent text chunks
- Chunk boundaries respect element boundaries (no mid-sentence splits)
"""

from __future__ import annotations

import re

from src.config import settings
from src.models import Chunk, ChunkType
from src.parsers.base import ParsedElement

_WORD_SPLIT = re.compile(r"\S+")


class SemanticChunker:
    def __init__(
        self,
        max_tokens: int | None = None,
        overlap_tokens: int | None = None,
    ):
        self.max_tokens = max_tokens or settings.chunk_size
        self.overlap_tokens = overlap_tokens or settings.chunk_overlap

    def chunk(
        self,
        elements: list[ParsedElement],
        document_id: str,
        tenant_id: str,
        collection_id: str,
    ) -> list[Chunk]:
        """Convert parsed elements into chunks ready for embedding."""
        chunks: list[Chunk] = []
        chunk_index = 0
        buffer: list[str] = []
        buffer_tokens = 0
        current_heading: str | None = None
        current_page: int | None = None

        for element in elements:
            # Section headings: flush buffer and update heading context
            if element.element_type == ChunkType.SECTION_HEADING:
                if buffer:
                    chunks.append(
                        self._make_chunk(
                            content="\n".join(buffer),
                            chunk_type=ChunkType.TEXT,
                            chunk_index=chunk_index,
                            document_id=document_id,
                            tenant_id=tenant_id,
                            collection_id=collection_id,
                            page_number=current_page,
                            section_heading=current_heading,
                        )
                    )
                    chunk_index += 1
                    buffer = []
                    buffer_tokens = 0

                current_heading = element.content
                current_page = element.page_number
                continue

            # Tables: always get their own chunk, never merged with text
            if element.element_type == ChunkType.TABLE:
                if buffer:
                    chunks.append(
                        self._make_chunk(
                            content="\n".join(buffer),
                            chunk_type=ChunkType.TEXT,
                            chunk_index=chunk_index,
                            document_id=document_id,
                            tenant_id=tenant_id,
                            collection_id=collection_id,
                            page_number=current_page,
                            section_heading=current_heading,
                        )
                    )
                    chunk_index += 1
                    buffer = []
                    buffer_tokens = 0

                table_content = element.content
                caption = element.metadata.get("caption", "")
                if caption:
                    table_content = f"{caption}\n\n{table_content}"

                chunks.append(
                    self._make_chunk(
                        content=table_content,
                        chunk_type=ChunkType.TABLE,
                        chunk_index=chunk_index,
                        document_id=document_id,
                        tenant_id=tenant_id,
                        collection_id=collection_id,
                        page_number=element.page_number,
                        section_heading=current_heading,
                        metadata=element.metadata,
                    )
                )
                chunk_index += 1
                continue

            # Figure captions: separate chunk
            if element.element_type == ChunkType.FIGURE_CAPTION:
                if buffer:
                    chunks.append(
                        self._make_chunk(
                            content="\n".join(buffer),
                            chunk_type=ChunkType.TEXT,
                            chunk_index=chunk_index,
                            document_id=document_id,
                            tenant_id=tenant_id,
                            collection_id=collection_id,
                            page_number=current_page,
                            section_heading=current_heading,
                        )
                    )
                    chunk_index += 1
                    buffer = []
                    buffer_tokens = 0

                chunks.append(
                    self._make_chunk(
                        content=element.content,
                        chunk_type=ChunkType.FIGURE_CAPTION,
                        chunk_index=chunk_index,
                        document_id=document_id,
                        tenant_id=tenant_id,
                        collection_id=collection_id,
                        page_number=element.page_number,
                        section_heading=current_heading,
                    )
                )
                chunk_index += 1
                continue

            # Regular text: accumulate until we hit the token limit
            current_page = element.page_number or current_page
            element_tokens = self._count_tokens(element.content)

            if buffer_tokens + element_tokens > self.max_tokens and buffer:
                chunks.append(
                    self._make_chunk(
                        content="\n".join(buffer),
                        chunk_type=ChunkType.TEXT,
                        chunk_index=chunk_index,
                        document_id=document_id,
                        tenant_id=tenant_id,
                        collection_id=collection_id,
                        page_number=current_page,
                        section_heading=current_heading,
                    )
                )
                chunk_index += 1
                buffer, buffer_tokens = self._compute_overlap(buffer)

            buffer.append(element.content)
            buffer_tokens += element_tokens

        # Don't forget remaining buffer
        if buffer:
            chunks.append(
                self._make_chunk(
                    content="\n".join(buffer),
                    chunk_type=ChunkType.TEXT,
                    chunk_index=chunk_index,
                    document_id=document_id,
                    tenant_id=tenant_id,
                    collection_id=collection_id,
                    page_number=current_page,
                    section_heading=current_heading,
                )
            )

        return chunks

    def _make_chunk(
        self,
        content: str,
        chunk_type: ChunkType,
        chunk_index: int,
        document_id: str,
        tenant_id: str,
        collection_id: str,
        page_number: int | None = None,
        section_heading: str | None = None,
        metadata: dict | None = None,
    ) -> Chunk:
        # Prepend section heading to text chunks for better retrieval context
        display_content = content
        if section_heading and chunk_type == ChunkType.TEXT:
            display_content = f"[{section_heading}]\n{content}"

        return Chunk(
            document_id=document_id,
            tenant_id=tenant_id,
            collection_id=collection_id,
            content=display_content,
            chunk_type=chunk_type,
            chunk_index=chunk_index,
            page_number=page_number,
            token_count=self._count_tokens(display_content),
            section_heading=section_heading,
            metadata=metadata or {},
        )

    def _count_tokens(self, text: str) -> int:
        """Approximate token count. Good enough for chunk boundary decisions.

        Using word count * 1.3 as a rough heuristic instead of tiktoken
        to avoid the Rust compiler dependency in dev environments.
        """
        words = _WORD_SPLIT.findall(text)
        return max(1, int(len(words) * 1.3))

    def _compute_overlap(self, buffer: list[str]) -> tuple[list[str], int]:
        """Keep some text from end of previous chunk for continuity."""
        if not self.overlap_tokens or not buffer:
            return [], 0

        overlap_parts: list[str] = []
        overlap_count = 0

        for part in reversed(buffer):
            tokens = self._count_tokens(part)
            if overlap_count + tokens > self.overlap_tokens:
                break
            overlap_parts.insert(0, part)
            overlap_count += tokens

        return overlap_parts, overlap_count
