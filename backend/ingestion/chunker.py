"""Configurable metadata-aware text chunking."""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass
from typing import Any, Optional

from .document_builder import SemanticDocument
from .logger import get_stage_logger


@dataclass
class DocumentChunk:
    """A single chunk derived from a SemanticDocument."""

    id: str
    document_id: str
    dataset_name: str
    domain: str
    chunk_index: int
    total_chunks: int
    content: str
    metadata: dict[str, Any]


def _split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Split text into overlapping character windows, preferring line/word boundaries."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    length = len(cleaned)

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            # Prefer breaking at a newline or space within the second half of the window.
            min_break = start + chunk_size // 2
            newline_pos = cleaned.rfind("\n", min_break, end)
            space_pos = cleaned.rfind(" ", min_break, end)
            split_pos = newline_pos if newline_pos != -1 else space_pos
            if split_pos != -1 and split_pos > start:
                end = split_pos

        segment = cleaned[start:end].strip()
        if segment:
            chunks.append(segment)

        if end >= length:
            break
        start = max(end - chunk_overlap, start + 1)

    return chunks


def _chunk_id(document_id: str, chunk_index: int) -> str:
    raw = f"{document_id}:{chunk_index}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def chunk_document(
    document: SemanticDocument,
    *,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[DocumentChunk]:
    """Chunk a single SemanticDocument while preserving and enriching metadata."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size.")

    segments = _split_text(document.text, chunk_size, chunk_overlap)
    total = len(segments)
    chunks: list[DocumentChunk] = []

    for idx, segment in enumerate(segments):
        chunk_meta = {
            **document.metadata,
            "chunk_index": idx,
            "total_chunks": total,
        }
        chunks.append(
            DocumentChunk(
                id=_chunk_id(document.document_id, idx),
                document_id=document.document_id,
                dataset_name=document.dataset_name,
                domain=document.domain,
                chunk_index=idx,
                total_chunks=total,
                content=segment,
                metadata=chunk_meta,
            )
        )
    return chunks


def chunk_documents(
    documents: list[SemanticDocument],
    *,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
    logger: Optional[logging.Logger] = None,
    progress_interval: int = 2500,
) -> list[DocumentChunk]:
    """Chunk a list of SemanticDocuments with batch-level progress logging."""
    log = get_stage_logger("CHUNK", logger)
    if not documents:
        log.info("No semantic documents to chunk.")
        return []

    total = len(documents)
    started = time.perf_counter()
    log.info(
        "Starting document chunking (documents=%d, chunk_size=%d, overlap=%d)...",
        total,
        chunk_size,
        chunk_overlap,
    )

    all_chunks: list[DocumentChunk] = []
    for idx, doc in enumerate(documents, start=1):
        all_chunks.extend(
            chunk_document(doc, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        )
        if total >= progress_interval and idx % progress_interval == 0 and idx < total:
            log.progress(
                "%d/%d documents processed (chunks=%d, remaining=%d).",
                idx,
                total,
                len(all_chunks),
                total - idx,
            )

    elapsed = time.perf_counter() - started
    log.success("%d chunks created from %d documents in %.2fs.", len(all_chunks), total, elapsed)
    return all_chunks
