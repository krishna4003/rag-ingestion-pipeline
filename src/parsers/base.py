"""Base class for parser adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.models import ChunkType


class ParsedElement:
    """Intermediate representation — what parsers produce and the chunker consumes."""

    def __init__(
        self,
        content: str,
        element_type: ChunkType,
        page_number: int | None = None,
        section_heading: str | None = None,
        metadata: dict[str, Any] | None = None,
    ):
        self.content = content
        self.element_type = element_type
        self.page_number = page_number
        self.section_heading = section_heading
        self.metadata = metadata or {}


class ParserAdapter(ABC):
    """Interface for parser adapters. Each format (ADI, Docling, etc.) implements this."""

    @abstractmethod
    def can_parse(self, parser_output: dict[str, Any]) -> bool:
        """Return True if this adapter handles the given JSON structure."""
        ...

    @abstractmethod
    def parse(self, parser_output: dict[str, Any]) -> list[ParsedElement]:
        """Transform parser output into normalized elements."""
        ...
