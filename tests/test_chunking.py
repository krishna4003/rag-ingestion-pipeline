"""Tests for semantic chunking."""

from __future__ import annotations

from src.chunking import SemanticChunker
from src.models import ChunkType
from src.parsers.base import ParsedElement


class TestSemanticChunker:
    """Tests for the semantic chunking strategy."""

    def setup_method(self):
        self.chunker = SemanticChunker(max_tokens=50, overlap_tokens=10)

    def test_basic_chunking(self):
        elements = [
            ParsedElement(content="First paragraph of text.", element_type=ChunkType.TEXT, page_number=1),
            ParsedElement(content="Second paragraph of text.", element_type=ChunkType.TEXT, page_number=1),
        ]

        chunks = self.chunker.chunk(elements, "doc1", "tenant1", "col1")

        assert len(chunks) >= 1
        assert chunks[0].document_id == "doc1"
        assert chunks[0].tenant_id == "tenant1"
        assert chunks[0].collection_id == "col1"

    def test_table_not_split(self):
        long_table = "| Col1 | Col2 |\n| --- | --- |\n" + "\n".join(
            [f"| Row {i} | Value {i} |" for i in range(50)]
        )
        elements = [
            ParsedElement(content="Some text before.", element_type=ChunkType.TEXT, page_number=1),
            ParsedElement(content=long_table, element_type=ChunkType.TABLE, page_number=1),
            ParsedElement(content="Some text after.", element_type=ChunkType.TEXT, page_number=1),
        ]

        chunks = self.chunker.chunk(elements, "doc1", "tenant1", "col1")

        table_chunks = [c for c in chunks if c.chunk_type == ChunkType.TABLE]
        assert len(table_chunks) == 1
        assert "Row 49" in table_chunks[0].content

    def test_section_heading_context(self):
        elements = [
            ParsedElement(
                content="Benefits Overview",
                element_type=ChunkType.SECTION_HEADING,
                page_number=1,
            ),
            ParsedElement(
                content="Your plan covers the following services.",
                element_type=ChunkType.TEXT,
                page_number=1,
                section_heading="Benefits Overview",
            ),
        ]

        chunks = self.chunker.chunk(elements, "doc1", "tenant1", "col1")

        text_chunks = [c for c in chunks if c.chunk_type == ChunkType.TEXT]
        assert len(text_chunks) == 1
        assert text_chunks[0].section_heading == "Benefits Overview"
        # Section heading prepended for retrieval context
        assert "[Benefits Overview]" in text_chunks[0].content

    def test_figure_caption_separate_chunk(self):
        elements = [
            ParsedElement(content="Some text.", element_type=ChunkType.TEXT, page_number=1),
            ParsedElement(
                content="Figure 1: Coverage Map",
                element_type=ChunkType.FIGURE_CAPTION,
                page_number=2,
            ),
        ]

        chunks = self.chunker.chunk(elements, "doc1", "tenant1", "col1")

        caption_chunks = [c for c in chunks if c.chunk_type == ChunkType.FIGURE_CAPTION]
        assert len(caption_chunks) == 1
        assert caption_chunks[0].content == "Figure 1: Coverage Map"
        assert caption_chunks[0].page_number == 2

    def test_chunk_index_sequential(self):
        elements = [
            ParsedElement(content="Para 1.", element_type=ChunkType.TEXT, page_number=1),
            ParsedElement(content="Table content.", element_type=ChunkType.TABLE, page_number=1),
            ParsedElement(content="Para 2.", element_type=ChunkType.TEXT, page_number=2),
        ]

        chunks = self.chunker.chunk(elements, "doc1", "tenant1", "col1")

        indices = [c.chunk_index for c in chunks]
        assert indices == sorted(indices)
        assert len(set(indices)) == len(indices)  # All unique

    def test_token_count_populated(self):
        elements = [
            ParsedElement(content="Hello world.", element_type=ChunkType.TEXT, page_number=1),
        ]

        chunks = self.chunker.chunk(elements, "doc1", "tenant1", "col1")
        assert chunks[0].token_count > 0

    def test_empty_input(self):
        chunks = self.chunker.chunk([], "doc1", "tenant1", "col1")
        assert chunks == []

    def test_overflow_creates_multiple_chunks(self):
        """When text exceeds max_tokens, it should be split into multiple chunks."""
        # Create many elements that together exceed the token limit
        elements = [
            ParsedElement(
                content=f"This is paragraph number {i} with enough content to consume tokens.",
                element_type=ChunkType.TEXT,
                page_number=1,
            )
            for i in range(20)
        ]

        chunks = self.chunker.chunk(elements, "doc1", "tenant1", "col1")
        assert len(chunks) > 1
