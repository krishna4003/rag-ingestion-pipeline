"""Parser registry — auto-detects format and dispatches to correct adapter."""

from __future__ import annotations

from typing import Any

from src.parsers.azure_adi import AzureADIParser
from src.parsers.base import ParsedElement, ParserAdapter
from src.parsers.docling import DoclingParser


class ParserRegistry:
    """Holds registered adapters and picks the right one for a given input."""

    def __init__(self) -> None:
        self._adapters: list[ParserAdapter] = [
            AzureADIParser(),
            DoclingParser(),
        ]

    def register(self, adapter: ParserAdapter) -> None:
        """Add a new parser adapter (for extensibility)."""
        self._adapters.append(adapter)

    def detect_and_parse(self, parser_output: dict[str, Any]) -> list[ParsedElement]:
        """Try each adapter until one claims it can handle the input."""
        for adapter in self._adapters:
            if adapter.can_parse(parser_output):
                return adapter.parse(parser_output)

        raise ValueError(
            "No parser adapter could handle the given output. "
            "Supported formats: Azure Document Intelligence, Docling."
        )
