"""Adapter for Docling (DoclingDocument) parser output.

Handles the JSON structure with: schema_name, body (with $ref children), texts, tables, pictures.
"""

from __future__ import annotations

from typing import Any

from src.models import ChunkType
from src.parsers.base import ParsedElement, ParserAdapter


class DoclingParser(ParserAdapter):

    def can_parse(self, parser_output: dict[str, Any]) -> bool:
        return parser_output.get("schema_name") == "DoclingDocument"

    def parse(self, parser_output: dict[str, Any]) -> list[ParsedElement]:
        elements: list[ParsedElement] = []

        # Build lookup for text items (used for caption resolution)
        texts_map: dict[str, dict[str, Any]] = {}
        for text_item in parser_output.get("texts", []):
            self_ref = text_item.get("self_ref", "")
            if self_ref:
                texts_map[self_ref] = text_item

        current_heading: str | None = None

        # Walk through body children in document order
        body = parser_output.get("body", {})
        children = body.get("children", [])

        for child_ref_obj in children:
            ref = child_ref_obj.get("$ref", "")

            if ref.startswith("#/texts/"):
                text_item = self._resolve_text(ref, texts_map, parser_output)
                if not text_item:
                    continue

                content = text_item.get("text", "").strip()
                if not content:
                    continue

                label = text_item.get("label", "text")
                page_number = self._get_page_number(text_item)

                if label == "section_header":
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

            elif ref.startswith("#/tables/"):
                table = self._resolve_table(ref, parser_output)
                if not table:
                    continue

                table_md = self._table_to_markdown(table)
                if not table_md:
                    continue

                page_number = self._get_page_number(table)
                caption = self._resolve_caption(table, texts_map, parser_output)

                elements.append(
                    ParsedElement(
                        content=table_md,
                        element_type=ChunkType.TABLE,
                        page_number=page_number,
                        section_heading=current_heading,
                        metadata={"caption": caption} if caption else {},
                    )
                )

        # Pictures (just store captions)
        for picture in parser_output.get("pictures", []):
            caption = self._resolve_caption(picture, texts_map, parser_output)
            if caption:
                page_number = self._get_page_number(picture)
                elements.append(
                    ParsedElement(
                        content=caption,
                        element_type=ChunkType.FIGURE_CAPTION,
                        page_number=page_number,
                        section_heading=current_heading,
                    )
                )

        return elements

    def _resolve_text(
        self, ref: str, texts_map: dict, parser_output: dict
    ) -> dict[str, Any] | None:
        """Resolve a text reference — try self_ref lookup first, fall back to index."""
        text_item = texts_map.get(ref)
        if text_item:
            return text_item

        # Fall back to index-based lookup
        idx_str = ref.split("/")[-1]
        texts = parser_output.get("texts", [])
        try:
            idx = int(idx_str)
            if idx < len(texts):
                return texts[idx]
        except (ValueError, IndexError):
            pass
        return None

    def _get_page_number(self, item: dict[str, Any]) -> int | None:
        prov = item.get("prov", [])
        if prov:
            return prov[0].get("page_no")
        return None

    def _resolve_table(self, ref: str, parser_output: dict[str, Any]) -> dict | None:
        tables = parser_output.get("tables", [])
        idx_str = ref.split("/")[-1]
        try:
            idx = int(idx_str)
            if idx < len(tables):
                return tables[idx]
        except (ValueError, IndexError):
            pass
        # Fallback: match by self_ref
        for table in tables:
            if table.get("self_ref") == ref:
                return table
        return None

    def _resolve_caption(
        self, item: dict[str, Any], texts_map: dict, parser_output: dict
    ) -> str:
        """Resolve caption text from $ref pointers."""
        captions = item.get("captions", [])
        parts = []
        for cap_ref_obj in captions:
            cap_ref = cap_ref_obj.get("$ref", "")
            text_item = texts_map.get(cap_ref)
            if not text_item:
                idx_str = cap_ref.split("/")[-1]
                texts = parser_output.get("texts", [])
                try:
                    idx = int(idx_str)
                    if idx < len(texts):
                        text_item = texts[idx]
                except (ValueError, IndexError):
                    continue
            if text_item:
                parts.append(text_item.get("text", ""))
        return " ".join(parts).strip()

    def _table_to_markdown(self, table: dict[str, Any]) -> str:
        """Convert Docling table cells to markdown."""
        data = table.get("data", {})
        cells = data.get("table_cells", [])
        if not cells:
            return ""

        num_rows = data.get("num_rows", 0)
        num_cols = data.get("num_cols", 0)

        # Infer dimensions if not provided
        if num_rows == 0 or num_cols == 0:
            for cell in cells:
                num_rows = max(num_rows, cell.get("end_row_offset_idx", 0))
                num_cols = max(num_cols, cell.get("end_col_offset_idx", 0))

        if num_rows == 0 or num_cols == 0:
            return ""

        grid: list[list[str]] = [["" for _ in range(num_cols)] for _ in range(num_rows)]
        header_row_count = 0

        for cell in cells:
            r = cell.get("start_row_offset_idx", 0)
            c = cell.get("start_col_offset_idx", 0)
            if r < num_rows and c < num_cols:
                grid[r][c] = cell.get("text", "")
            if cell.get("column_header", False):
                header_row_count = max(header_row_count, r + 1)

        if header_row_count == 0:
            header_row_count = 1

        lines = []
        for i, row in enumerate(grid):
            lines.append("| " + " | ".join(row) + " |")
            if i == header_row_count - 1:
                lines.append("| " + " | ".join(["---"] * num_cols) + " |")

        return "\n".join(lines)
