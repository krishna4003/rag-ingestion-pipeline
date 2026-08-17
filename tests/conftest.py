"""Shared test fixtures."""

from __future__ import annotations

import json
from typing import Any

import pytest


@pytest.fixture
def azure_adi_sample() -> dict[str, Any]:
    """Sample Azure Document Intelligence parser output."""
    return {
        "paragraphs": [
            {
                "content": "All amounts shown are in-network rates.",
                "role": None,
                "bounding_regions": [{"page_number": 1, "polygon": [0.5, 0.7, 4.2, 0.7, 4.2, 0.9, 0.5, 0.9]}],
                "spans": [{"offset": 0, "length": 40}],
            },
            {
                "content": "Annual Deductible",
                "role": "sectionHeading",
                "bounding_regions": [{"page_number": 1, "polygon": [0.5, 1.0, 3.0, 1.0, 3.0, 1.2, 0.5, 1.2]}],
                "spans": [{"offset": 41, "length": 17}],
            },
            {
                "content": "The annual deductible is $500 per individual.",
                "role": None,
                "bounding_regions": [{"page_number": 1, "polygon": [0.5, 1.3, 5.0, 1.3, 5.0, 1.5, 0.5, 1.5]}],
                "spans": [{"offset": 58, "length": 46}],
            },
        ],
        "tables": [
            {
                "row_count": 3,
                "column_count": 2,
                "cells": [
                    {"row_index": 0, "column_index": 0, "content": "Service", "kind": "columnHeader"},
                    {"row_index": 0, "column_index": 1, "content": "Your Cost", "kind": "columnHeader"},
                    {"row_index": 1, "column_index": 0, "content": "Primary Care Visit", "kind": "content"},
                    {"row_index": 1, "column_index": 1, "content": "$20 copay", "kind": "content"},
                    {"row_index": 2, "column_index": 0, "content": "Specialist Visit", "kind": "content"},
                    {"row_index": 2, "column_index": 1, "content": "$40 copay", "kind": "content"},
                ],
                "bounding_regions": [{"page_number": 1}],
                "spans": [{"offset": 58, "length": 200}],
                "caption": {"content": "Table 1: Cost Sharing Summary"},
            }
        ],
        "figures": [
            {
                "bounding_regions": [{"page_number": 2, "polygon": [1.0, 3.0, 5.0, 3.0, 5.0, 6.5, 1.0, 6.5]}],
                "spans": [{"offset": 350, "length": 0}],
                "caption": {"content": "Figure 1: Network Coverage Map"},
            }
        ],
        "pages": [
            {"page_number": 1, "width": 8.5, "height": 11.0, "spans": [{"offset": 0, "length": 600}]}
        ],
        "content": "All amounts shown are in-network rates.\nAnnual Deductible\n...",
    }


@pytest.fixture
def docling_sample() -> dict[str, Any]:
    """Sample Docling parser output."""
    return {
        "schema_name": "DoclingDocument",
        "version": "1.3.0",
        "name": "benefit_summary",
        "origin": {
            "mimetype": "application/pdf",
            "binary_hash": "a3f5...",
            "filename": "benefit_summary.pdf",
        },
        "body": {
            "self_ref": "#/body",
            "children": [
                {"$ref": "#/texts/0"},
                {"$ref": "#/texts/1"},
                {"$ref": "#/tables/0"},
            ],
            "label": "unspecified",
        },
        "texts": [
            {
                "self_ref": "#/texts/0",
                "parent": {"$ref": "#/body"},
                "label": "section_header",
                "prov": [{"page_no": 1, "bbox": {"l": 36, "t": 700, "r": 400, "b": 720}, "coord_origin": "BOTTOMLEFT", "charspan": [0, 17]}],
                "text": "Annual Deductible",
            },
            {
                "self_ref": "#/texts/1",
                "parent": {"$ref": "#/body"},
                "label": "text",
                "prov": [{"page_no": 1, "bbox": {"l": 36, "t": 670, "r": 540, "b": 690}, "coord_origin": "BOTTOMLEFT", "charspan": [18, 95]}],
                "text": "All amounts shown are in-network rates.",
            },
        ],
        "tables": [
            {
                "self_ref": "#/tables/0",
                "parent": {"$ref": "#/body"},
                "label": "table",
                "prov": [{"page_no": 1, "bbox": {"l": 36, "t": 400, "r": 540, "b": 650}, "coord_origin": "BOTTOMLEFT"}],
                "data": {
                    "table_cells": [
                        {"start_row_offset_idx": 0, "end_row_offset_idx": 1, "start_col_offset_idx": 0, "end_col_offset_idx": 1, "text": "Service", "column_header": True},
                        {"start_row_offset_idx": 0, "end_row_offset_idx": 1, "start_col_offset_idx": 1, "end_col_offset_idx": 2, "text": "Your Cost", "column_header": True},
                        {"start_row_offset_idx": 1, "end_row_offset_idx": 2, "start_col_offset_idx": 0, "end_col_offset_idx": 1, "text": "Primary Care Visit", "column_header": False},
                        {"start_row_offset_idx": 1, "end_row_offset_idx": 2, "start_col_offset_idx": 1, "end_col_offset_idx": 2, "text": "$20 copay", "column_header": False},
                    ],
                    "num_rows": 2,
                    "num_cols": 2,
                },
                "captions": [{"$ref": "#/texts/5"}],
            }
        ],
        "pictures": [
            {
                "self_ref": "#/pictures/0",
                "parent": {"$ref": "#/body"},
                "label": "picture",
                "prov": [{"page_no": 2, "bbox": {"l": 72, "t": 300, "r": 540, "b": 580}, "coord_origin": "BOTTOMLEFT"}],
                "captions": [{"$ref": "#/texts/6"}],
            }
        ],
        "pages": {
            "1": {"size": {"width": 612, "height": 792}},
            "2": {"size": {"width": 612, "height": 792}},
        },
    }


@pytest.fixture
def azure_adi_bytes(azure_adi_sample: dict) -> bytes:
    """Azure ADI sample as bytes."""
    return json.dumps(azure_adi_sample).encode("utf-8")


@pytest.fixture
def docling_bytes(docling_sample: dict) -> bytes:
    """Docling sample as bytes."""
    return json.dumps(docling_sample).encode("utf-8")
