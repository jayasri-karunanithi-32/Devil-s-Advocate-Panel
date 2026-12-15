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
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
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
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding VECTOR(768) NOT NULL,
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
    query_embedding VECTOR(768),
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
GRANT EXECUTE ON FUNCTION public.match_document_chunks(VECTOR(768), INTEGER, TEXT, TEXT) TO service_role;
