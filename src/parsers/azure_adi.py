"""Adapter for Azure Document Intelligence (ADI) parser output.

Handles the JSON structure with top-level: paragraphs, tables, figures, pages, content.
"""

from __future__ import annotations

from typing import Any

from src.models import ChunkType
from src.parsers.base import ParsedElement, ParserAdapter


class AzureADIParser(ParserAdapter):

    def can_parse(self, parser_output: dict[str, Any]) -> bool:
        # ADI always has "paragraphs" and "pages" at the top level
        return "paragraphs" in parser_output and "pages" in parser_output

    def parse(self, parser_output: dict[str, Any]) -> list[ParsedElement]:
        elements: list[ParsedElement] = []
        current_heading: str | None = None

        # Paragraphs (includes regular text and section headings)
        for para in parser_output.get("paragraphs", []):
            content = para.get("content", "").strip()
            if not content:
                continue

            role = para.get("role")
            page_number = self._get_page_number(para)

            if role == "sectionHeading":
                current_heading = content
                elements.append(
                    ParsedElement(
                        content=content,
                        element_type=ChunkType.SECTION_HEADING,
                        page_number=page_number,
                        section_heading=current_heading,
                    )
                )
            else:
                elements.append(
                    ParsedElement(
                        content=content,
                        element_type=ChunkType.TEXT,
                        page_number=page_number,
                        section_heading=current_heading,
                    )
                )

        # Tables → convert to markdown representation
        for table in parser_output.get("tables", []):
            table_md = self._table_to_markdown(table)
            if not table_md:
                continue

            page_number = None
            bounding_regions = table.get("bounding_regions", [])
            if bounding_regions:
                page_number = bounding_regions[0].get("page_number")

            caption = ""
            if table.get("caption"):
                caption = table["caption"].get("content", "")

            elements.append(
                ParsedElement(
                    content=table_md,
                    element_type=ChunkType.TABLE,
                    page_number=page_number,
                    section_heading=current_heading,
                    metadata={"caption": caption} if caption else {},
                )
            )

        # Figures — we only store the caption text (no image data in embeddings)
        for figure in parser_output.get("figures", []):
            caption = ""
            if figure.get("caption"):
                caption = figure["caption"].get("content", "")
            if caption:
                page_number = None
                bounding_regions = figure.get("bounding_regions", [])
                if bounding_regions:
                    page_number = bounding_regions[0].get("page_number")

                elements.append(
                    ParsedElement(
                        content=caption,
                        element_type=ChunkType.FIGURE_CAPTION,
                        page_number=page_number,
                        section_heading=current_heading,
                    )
                )

        return elements

    def _get_page_number(self, para: dict[str, Any]) -> int | None:
        regions = para.get("bounding_regions", [])
        if regions:
            return regions[0].get("page_number")
        return None

    def _table_to_markdown(self, table: dict[str, Any]) -> str:
        """Convert ADI table cells into a markdown table string."""
        row_count = table.get("row_count", 0)
        col_count = table.get("column_count", 0)
        if row_count == 0 or col_count == 0:
            return ""

        grid: list[list[str]] = [["" for _ in range(col_count)] for _ in range(row_count)]
        for cell in table.get("cells", []):
            r = cell.get("row_index", 0)
            c = cell.get("column_index", 0)
            if r < row_count and c < col_count:
                grid[r][c] = cell.get("content", "")

        lines = []
        for i, row in enumerate(grid):
            lines.append("| " + " | ".join(row) + " |")
            if i == 0:
                lines.append("| " + " | ".join(["---"] * col_count) + " |")

        return "\n".join(lines)
