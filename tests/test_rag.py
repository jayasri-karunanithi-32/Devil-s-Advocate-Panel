"""Tests for RAG chunking, schema verification, and pgvector retrieval."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from database.supabase import check_supabase_connection, query_similar_chunks
from ingestion.chunker import chunk_documents
from ingestion.document_builder import SemanticDocument


def test_chunk_documents_and_connection_check_succeed() -> None:
    """Positive: chunks long semantic documents with overlap and verifies reachable tables."""
    long_text = " ".join(f"startup_metric_{i}" for i in range(180))
    doc = SemanticDocument(
        document_id="doc_1",
        dataset_name="verdict_data1",
        domain="verdict_startups",
        text=long_text,
        metadata={"company": "Acme"},
    )
    chunks = chunk_documents([doc], chunk_size=300, chunk_overlap=50)

    assert len(chunks) > 1
    assert all(c.metadata["company"] == "Acme" for c in chunks)
    assert chunks[0].chunk_index == 0

    mock_client = MagicMock()
    with patch("database.supabase.get_supabase_client", return_value=mock_client):
        status = check_supabase_connection()

    assert status["connected"] is True
    assert status["schema_ready"] is True


def test_query_similar_chunks_rejects_empty_embedding_and_missing_tables() -> None:
    """Negative: empty embedding raises ValueError and missing Supabase tables report schema_ready=False."""
    with pytest.raises(ValueError, match="non-empty"):
        query_similar_chunks([])

    mock_client = MagicMock()
    mock_client.table.return_value.select.return_value.limit.return_value.execute.side_effect = RuntimeError(
        "PGRST205: Could not find the table 'public.document_chunks'"
    )
    with patch("database.supabase.get_supabase_client", return_value=mock_client):
        status = check_supabase_connection(table_name="document_chunks")

    assert status["connected"] is True
    assert status["schema_ready"] is False
    assert "document_chunks" in status["missing_tables"]
