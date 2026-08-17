"""Tests for parser adapters."""

from __future__ import annotations

from typing import Any

import pytest

from src.models import ChunkType
from src.parsers.azure_adi import AzureADIParser
from src.parsers.docling import DoclingParser
from src.parsers.registry import ParserRegistry


class TestAzureADIParser:
    """Tests for Azure Document Intelligence parser adapter."""

    def setup_method(self):
        self.parser = AzureADIParser()

    def test_can_parse_valid_input(self, azure_adi_sample: dict[str, Any]):
        assert self.parser.can_parse(azure_adi_sample) is True

    def test_can_parse_invalid_input(self):
        assert self.parser.can_parse({"schema_name": "DoclingDocument"}) is False
        assert self.parser.can_parse({}) is False

    def test_parse_paragraphs(self, azure_adi_sample: dict[str, Any]):
        elements = self.parser.parse(azure_adi_sample)

        # First element is text
        assert elements[0].content == "All amounts shown are in-network rates."
        assert elements[0].element_type == ChunkType.TEXT
        assert elements[0].page_number == 1

    def test_parse_section_heading(self, azure_adi_sample: dict[str, Any]):
        elements = self.parser.parse(azure_adi_sample)

        # Second element is a section heading
        heading_elements = [e for e in elements if e.element_type == ChunkType.SECTION_HEADING]
        assert len(heading_elements) == 1
        assert heading_elements[0].content == "Annual Deductible"

    def test_parse_table(self, azure_adi_sample: dict[str, Any]):
        elements = self.parser.parse(azure_adi_sample)

        table_elements = [e for e in elements if e.element_type == ChunkType.TABLE]
        assert len(table_elements) == 1

        table = table_elements[0]
        assert "Service" in table.content
        assert "Your Cost" in table.content
        assert "$20 copay" in table.content
        assert table.metadata.get("caption") == "Table 1: Cost Sharing Summary"

    def test_parse_figure_caption(self, azure_adi_sample: dict[str, Any]):
        elements = self.parser.parse(azure_adi_sample)

        figure_elements = [e for e in elements if e.element_type == ChunkType.FIGURE_CAPTION]
        assert len(figure_elements) == 1
        assert figure_elements[0].content == "Figure 1: Network Coverage Map"
        assert figure_elements[0].page_number == 2

    def test_section_heading_propagation(self, azure_adi_sample: dict[str, Any]):
        elements = self.parser.parse(azure_adi_sample)

        # Elements after the heading should inherit it
        text_after_heading = [
            e for e in elements
            if e.element_type == ChunkType.TEXT and e.section_heading == "Annual Deductible"
        ]
        assert len(text_after_heading) >= 1


class TestDoclingParser:
    """Tests for Docling parser adapter."""

    def setup_method(self):
        self.parser = DoclingParser()

    def test_can_parse_valid_input(self, docling_sample: dict[str, Any]):
        assert self.parser.can_parse(docling_sample) is True

    def test_can_parse_invalid_input(self):
        assert self.parser.can_parse({"paragraphs": [], "pages": []}) is False
        assert self.parser.can_parse({}) is False

    def test_parse_section_header(self, docling_sample: dict[str, Any]):
        elements = self.parser.parse(docling_sample)

        heading_elements = [e for e in elements if e.element_type == ChunkType.SECTION_HEADING]
        assert len(heading_elements) == 1
        assert heading_elements[0].content == "Annual Deductible"
        assert heading_elements[0].page_number == 1

    def test_parse_text(self, docling_sample: dict[str, Any]):
        elements = self.parser.parse(docling_sample)

        text_elements = [e for e in elements if e.element_type == ChunkType.TEXT]
        assert len(text_elements) >= 1
        assert text_elements[0].content == "All amounts shown are in-network rates."

    def test_parse_table(self, docling_sample: dict[str, Any]):
        elements = self.parser.parse(docling_sample)

        table_elements = [e for e in elements if e.element_type == ChunkType.TABLE]
        assert len(table_elements) == 1
        assert "Service" in table_elements[0].content
        assert "Your Cost" in table_elements[0].content

    def test_heading_propagation(self, docling_sample: dict[str, Any]):
        elements = self.parser.parse(docling_sample)

        text_elements = [e for e in elements if e.element_type == ChunkType.TEXT]
        assert text_elements[0].section_heading == "Annual Deductible"


class TestParserRegistry:
    """Tests for parser auto-detection."""

    def setup_method(self):
        self.registry = ParserRegistry()

    def test_detect_azure_adi(self, azure_adi_sample: dict[str, Any]):
        elements = self.registry.detect_and_parse(azure_adi_sample)
        assert len(elements) > 0

    def test_detect_docling(self, docling_sample: dict[str, Any]):
        elements = self.registry.detect_and_parse(docling_sample)
        assert len(elements) > 0

    def test_unknown_format_raises(self):
        with pytest.raises(ValueError, match="No parser adapter"):
            self.registry.detect_and_parse({"unknown": "format"})
