"""Semantic document preparation for vector retrieval."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Optional

from .config import DatasetSpec
from .data_transformer import TransformedRecord
from .logger import get_stage_logger


@dataclass
class SemanticDocument:
    """Textual representation of a record with structured metadata for RAG."""

    document_id: str
    dataset_name: str
    domain: str
    text: str
    metadata: dict[str, Any]


def _format_label(column_name: str) -> str:
    return column_name.replace("_", " ").strip()


def build_document(record: TransformedRecord, spec: DatasetSpec) -> SemanticDocument | None:
    """Build a semantic document from a transformed record if enabled by its spec."""
    if not spec.include_semantic:
        return None

    lines: list[str] = [f"Dataset: {record.dataset_name} ({record.domain})"]
    for col in spec.semantic_columns:
        value = record.raw_row.get(col)
        if value not in (None, ""):
            lines.append(f"{_format_label(col)}: {value}")

    # Include key numerical metrics as context when present alongside semantic text.
    for col in spec.numeric_columns:
        value = record.metrics.get(col)
        if value is not None:
            lines.append(f"{_format_label(col)}: {value}")

    if len(lines) <= 1:
        return None

    metadata: dict[str, Any] = {
        "record_key": record.record_key,
        "dataset_name": record.dataset_name,
        "domain": record.domain,
    }
    optional_meta = {
        "entity_name": record.entity_name,
        "country_code": record.country_code,
        "country_name": record.country_name,
        "year": record.year,
        "industry": record.industry,
        "funding_stage": record.funding_stage,
    }
    for key, val in optional_meta.items():
        if val is not None:
            metadata[key] = val

    return SemanticDocument(
        document_id=record.id,
        dataset_name=record.dataset_name,
        domain=record.domain,
        text="\n".join(lines),
        metadata=metadata,
    )


def build_documents(
    records: list[TransformedRecord],
    spec: DatasetSpec,
    *,
    logger: Optional[logging.Logger] = None,
    progress_interval: int = 5000,
) -> list[SemanticDocument]:
    """Build semantic documents for all eligible records in a dataset."""
    log = get_stage_logger("DOCS", logger)
    if not spec.include_semantic:
        log.info("Skipping semantic document creation for SQL-only domain '%s'.", spec.domain)
        return []

    total = len(records)
    started = time.perf_counter()
    log.info("Building semantic documents (%d candidate records)...", total)

    documents: list[SemanticDocument] = []
    for idx, record in enumerate(records, start=1):
        doc = build_document(record, spec)
        if doc is not None:
            documents.append(doc)
        if total >= progress_interval and idx % progress_interval == 0 and idx < total:
            log.progress(
                "Document build: %d/%d records processed (created=%d, remaining=%d).",
                idx,
                total,
                len(documents),
                total - idx,
            )

    elapsed = time.perf_counter() - started
    log.success("%d documents created in %.2fs.", len(documents), elapsed)
    return documents
