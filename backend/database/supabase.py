"""Centralized Supabase client initialization and PostgreSQL/pgvector schema helpers."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any, Optional

from dotenv import load_dotenv

load_dotenv()


def _get_supabase_credentials() -> tuple[str, str]:
    """Read and validate Supabase URL and service-role/API key from environment."""
    url = os.getenv("SUPABASE_URL", "").strip()
    # Prefer service role key for ingestion writes; fall back to anon/api key if provided.
    key = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.getenv("SUPABASE_KEY", "").strip()
        or os.getenv("SUPABASE_ANON_KEY", "").strip()
    )
    missing: list[str] = []
    if not url:
        missing.append("SUPABASE_URL")
    if not key:
        missing.append("SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_KEY)")
    if missing:
        raise ValueError(
            f"Missing required Supabase environment variable(s): {', '.join(missing)}."
        )
    return url, key


@lru_cache(maxsize=1)
def get_supabase_client(
    url: Optional[str] = None,
    key: Optional[str] = None,
) -> Any:
    """Return a cached Supabase client instance.

    Imports `supabase` lazily so module imports succeed before dependencies
    or credentials are configured.
    """
    try:
        from supabase import create_client
    except ImportError as exc:
        raise ImportError(
            "The 'supabase' package is not installed. Run 'pip install -r requirements.txt'."
        ) from exc

    resolved_url = (url or "").strip()
    resolved_key = (key or "").strip()
    if not resolved_url or not resolved_key:
        env_url, env_key = _get_supabase_credentials()
        resolved_url = resolved_url or env_url
        resolved_key = resolved_key or env_key

    return create_client(resolved_url, resolved_key)


def reset_supabase_client_cache() -> None:
    """Clear the cached Supabase client (useful for tests or credential rotation)."""
    get_supabase_client.cache_clear()


def format_supabase_error(exc: Exception) -> str:
    """Format a Supabase/PostgREST exception concisely, stripping HTML error pages."""
    err_type = type(exc).__name__
    err_text = str(exc)
    lowered = err_text.lower()
    if "526" in err_text and ("hibernation-pool" in lowered or "invalid ssl certificate" in lowered):
        return (
            f"{err_type}: Supabase project is paused/hibernating or has an invalid origin SSL "
            "certificate (Cloudflare HTTP 526)."
        )
    if "<!doctype html" in lowered or "<html" in lowered:
        return f"{err_type}: Upstream HTML error response received from Supabase gateway."
    if len(err_text) > 300:
        return f"{err_type}: {err_text[:297]}..."
    return f"{err_type}: {err_text}"


def _is_missing_table_error(err_text: str) -> bool:
    return "PGRST205" in err_text or "Could not find the table" in err_text or "42P01" in err_text


def _is_permission_error(err_text: str) -> bool:
    return "42501" in err_text or "permission denied" in err_text.lower()


def check_supabase_connection(table_name: Optional[str] = None) -> dict[str, Any]:
    """Safely verify Supabase connectivity and schema readiness without writing data."""
    tables = (
        [table_name.strip()]
        if table_name and table_name.strip()
        else [
            os.getenv("SUPABASE_STRUCTURED_TABLE", "structured_records").strip() or "structured_records",
            os.getenv("SUPABASE_CHUNKS_TABLE", "document_chunks").strip() or "document_chunks",
            os.getenv("SUPABASE_RUNS_TABLE", "ingestion_runs").strip() or "ingestion_runs",
        ]
    )
    missing_tables: list[str] = []
    permission_denied: list[str] = []
    try:
        client = get_supabase_client()
        for tbl in tables:
            try:
                client.table(tbl).select("*").limit(1).execute()
            except Exception as exc:
                err_text = str(exc)
                if _is_missing_table_error(err_text):
                    missing_tables.append(tbl)
                elif _is_permission_error(err_text):
                    permission_denied.append(tbl)
                else:
                    raise
    except Exception as exc:
        return {
            "connected": False,
            "schema_ready": False,
            "tables_checked": tables,
            "error": format_supabase_error(exc),
        }

    if missing_tables or permission_denied:
        parts: list[str] = []
        if missing_tables:
            parts.append(f"missing table(s): {', '.join(missing_tables)}")
        if permission_denied:
            parts.append(f"permission denied on table(s): {', '.join(permission_denied)}")
        return {
            "connected": True,
            "schema_ready": False,
            "tables_checked": tables,
            "missing_tables": missing_tables,
            "permission_denied": permission_denied,
            "message": f"Supabase connected, but {'; '.join(parts)}.",
        }
    return {
        "connected": True,
        "schema_ready": True,
        "tables_checked": tables,
        "message": f"Supabase connection verified; all tables reachable ({', '.join(tables)}).",
    }


def get_schema_sql(embedding_dim: int = 768) -> str:
    """Return PostgreSQL + pgvector DDL for structured records and semantic chunks."""
    if embedding_dim <= 0:
        raise ValueError("embedding_dim must be a positive integer.")

    return f"""
-- Enable pgvector extension for semantic embeddings
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Structured numerical & tabular records for SQL retrieval
CREATE TABLE IF NOT EXISTS structured_records (
    id TEXT PRIMARY KEY,
    dataset_name TEXT NOT NULL,
    domain TEXT NOT NULL,
    record_key TEXT NOT NULL,
    entity_name TEXT,
    country_code TEXT,
    country_name TEXT,
    year INTEGER,
    industry TEXT,
    funding_stage TEXT,
    metrics JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    attributes JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_structured_dataset ON structured_records (dataset_name);
CREATE INDEX IF NOT EXISTS idx_structured_domain ON structured_records (domain);
CREATE INDEX IF NOT EXISTS idx_structured_country_year ON structured_records (country_code, year);
CREATE INDEX IF NOT EXISTS idx_structured_industry ON structured_records (industry);
CREATE INDEX IF NOT EXISTS idx_structured_metrics_gin ON structured_records USING GIN (metrics);

-- 2. Semantic document chunks & Gemini embeddings for vector retrieval
CREATE TABLE IF NOT EXISTS document_chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    dataset_name TEXT NOT NULL,
    domain TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    total_chunks INTEGER NOT NULL,
    content TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb,
    embedding VECTOR({embedding_dim}) NOT NULL,
    embedding_model TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chunks_dataset ON document_chunks (dataset_name);
CREATE INDEX IF NOT EXISTS idx_chunks_domain ON document_chunks (domain);
CREATE INDEX IF NOT EXISTS idx_chunks_metadata_gin ON document_chunks USING GIN (metadata);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw
    ON document_chunks USING hnsw (embedding vector_cosine_ops);

-- 3. Ingestion audit log per dataset run
CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id TEXT PRIMARY KEY,
    dataset_name TEXT NOT NULL,
    status TEXT NOT NULL,
    rows_loaded INTEGER NOT NULL DEFAULT 0,
    rows_valid INTEGER NOT NULL DEFAULT 0,
    rows_invalid INTEGER NOT NULL DEFAULT 0,
    structured_upserted INTEGER NOT NULL DEFAULT 0,
    chunks_upserted INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

-- 4. Cosine similarity RPC for pgvector retrieval
CREATE OR REPLACE FUNCTION match_document_chunks(
    query_embedding VECTOR({embedding_dim}),
    match_count INTEGER DEFAULT 5,
    filter_domain TEXT DEFAULT NULL,
    filter_dataset TEXT DEFAULT NULL
)
RETURNS TABLE (
    id TEXT,
    document_id TEXT,
    dataset_name TEXT,
    domain TEXT,
    chunk_index INTEGER,
    content TEXT,
    metadata JSONB,
    similarity DOUBLE PRECISION
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        dc.id,
        dc.document_id,
        dc.dataset_name,
        dc.domain,
        dc.chunk_index,
        dc.content,
        dc.metadata,
        1 - (dc.embedding <=> query_embedding) AS similarity
    FROM document_chunks dc
    WHERE (filter_domain IS NULL OR dc.domain = filter_domain)
      AND (filter_dataset IS NULL OR dc.dataset_name = filter_dataset)
    ORDER BY dc.embedding <=> query_embedding
    LIMIT GREATEST(match_count, 1);
END;
$$;

-- 5. Privileges for Supabase service_role (and read/RPC access for API roles)
GRANT USAGE ON SCHEMA public TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
    public.structured_records,
    public.document_chunks,
    public.ingestion_runs
TO service_role;
GRANT EXECUTE ON FUNCTION public.match_document_chunks(VECTOR({embedding_dim}), INTEGER, TEXT, TEXT) TO service_role;
""".strip()


def query_similar_chunks(
    query_embedding: list[float],
    *,
    match_count: int = 5,
    filter_domain: Optional[str] = None,
    filter_dataset: Optional[str] = None,
    client: Optional[Any] = None,
) -> list[dict[str, Any]]:
    """Retrieve top-k semantically similar document chunks via pgvector RPC."""
    if not query_embedding:
        raise ValueError("query_embedding must be non-empty.")
    sb = client or get_supabase_client()
    params: dict[str, Any] = {
        "query_embedding": query_embedding,
        "match_count": max(1, match_count),
        "filter_domain": filter_domain,
        "filter_dataset": filter_dataset,
    }
    response = sb.rpc("match_document_chunks", params).execute()
    return list(getattr(response, "data", None) or [])


def get_table_counts(
    tables: Optional[list[str]] = None,
    *,
    client: Optional[Any] = None,
) -> dict[str, int]:
    """Return exact row counts for the configured Supabase ingestion tables."""
    sb = client or get_supabase_client()
    targets = tables or [
        os.getenv("SUPABASE_STRUCTURED_TABLE", "structured_records").strip() or "structured_records",
        os.getenv("SUPABASE_CHUNKS_TABLE", "document_chunks").strip() or "document_chunks",
        os.getenv("SUPABASE_RUNS_TABLE", "ingestion_runs").strip() or "ingestion_runs",
    ]
    counts: dict[str, int] = {}
    for tbl in targets:
        res = sb.table(tbl).select("*", count="exact").limit(1).execute()
        counts[tbl] = int(getattr(res, "count", 0) or 0)
    return counts
