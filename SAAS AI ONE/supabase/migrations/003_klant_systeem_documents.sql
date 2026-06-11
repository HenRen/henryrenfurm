-- WBS 1A.5.4 — klant_systeem_documents + sync-tabellen
-- Run via Supabase dashboard → SQL editor, or: supabase db push

-- ── Enable pgvector (already enabled in 001_initial_schema.sql — idempotent) ──
CREATE EXTENSION IF NOT EXISTS vector;

-- ── Main vector store tabel ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS klant_systeem_documents (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    bron_systeem        text NOT NULL CHECK (bron_systeem IN ('exact_online','afas','m365','sql','api')),
    record_id           text NOT NULL,
    chunk_index         integer NOT NULL DEFAULT 0,
    title               text NOT NULL DEFAULT '',
    content             text NOT NULL,
    content_hash        text NOT NULL,          -- SHA-256 for deduplication (1A.5.5)
    metadata            jsonb NOT NULL DEFAULT '{}',
    embedding           vector(768),            -- nomic-embed-text output dimension
    actief              boolean NOT NULL DEFAULT true,
    gesynchroniseerd_op timestamptz NOT NULL DEFAULT now(),
    created_at          timestamptz NOT NULL DEFAULT now()
);

-- Unique constraint: one chunk per (tenant, system, record, chunk_index)
ALTER TABLE klant_systeem_documents
    ADD CONSTRAINT uq_klant_doc_chunk
    UNIQUE (tenant_id, bron_systeem, record_id, chunk_index);

-- HNSW index for fast approximate nearest-neighbour search (pgvector >= 0.5)
-- ef_construction=128 balances build time vs recall quality
CREATE INDEX IF NOT EXISTS idx_klant_docs_embedding
    ON klant_systeem_documents
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 128);

-- Supporting indexes
CREATE INDEX IF NOT EXISTS idx_klant_docs_tenant
    ON klant_systeem_documents (tenant_id, bron_systeem, actief);

CREATE INDEX IF NOT EXISTS idx_klant_docs_hash
    ON klant_systeem_documents (content_hash);

CREATE INDEX IF NOT EXISTS idx_klant_docs_sync
    ON klant_systeem_documents (tenant_id, gesynchroniseerd_op);

-- ── RLS ─────────────────────────────────────────────────────────────────────
ALTER TABLE klant_systeem_documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY "klant_docs_tenant_select" ON klant_systeem_documents
    FOR SELECT USING (tenant_id = my_tenant_id());

CREATE POLICY "klant_docs_tenant_insert" ON klant_systeem_documents
    FOR INSERT WITH CHECK (tenant_id = my_tenant_id());

CREATE POLICY "klant_docs_tenant_update" ON klant_systeem_documents
    FOR UPDATE USING (tenant_id = my_tenant_id());

CREATE POLICY "klant_docs_tenant_delete" ON klant_systeem_documents
    FOR DELETE USING (tenant_id = my_tenant_id());

GRANT SELECT, INSERT, UPDATE, DELETE ON klant_systeem_documents TO authenticated;

-- ── RPC: similarity search (WBS 1A.6.2) ─────────────────────────────────────
CREATE OR REPLACE FUNCTION match_klant_docs(
    query_embedding   vector(768),
    match_tenant_id   uuid,
    match_count       integer DEFAULT 10,
    bron_filter       text    DEFAULT NULL,
    metadata_filter   jsonb   DEFAULT NULL
)
RETURNS TABLE (
    id              uuid,
    tenant_id       uuid,
    bron_systeem    text,
    record_id       text,
    chunk_index     integer,
    title           text,
    content         text,
    metadata        jsonb,
    similarity      float
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        d.id,
        d.tenant_id,
        d.bron_systeem,
        d.record_id,
        d.chunk_index,
        d.title,
        d.content,
        d.metadata,
        1 - (d.embedding <=> query_embedding) AS similarity
    FROM klant_systeem_documents d
    WHERE
        d.tenant_id = match_tenant_id
        AND d.actief = true
        AND (bron_filter IS NULL OR d.bron_systeem = bron_filter)
        AND (metadata_filter IS NULL OR d.metadata @> metadata_filter)
    ORDER BY d.embedding <=> query_embedding
    LIMIT match_count;
END;
$$;

-- ── Sync-status tabellen (WBS 1A.7.3 + 1A.7.4) ──────────────────────────────
CREATE TABLE IF NOT EXISTS klant_sync_runs (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    bron_systeem        text NOT NULL,
    gestart_op          timestamptz NOT NULL DEFAULT now(),
    voltooid_op         timestamptz,
    records_verwerkt    integer NOT NULL DEFAULT 0,
    records_nieuw       integer NOT NULL DEFAULT 0,
    records_gewijzigd   integer NOT NULL DEFAULT 0,
    records_ongewijzigd integer NOT NULL DEFAULT 0,
    fouten              integer NOT NULL DEFAULT 0,
    status              text NOT NULL DEFAULT 'running' CHECK (status IN ('running','voltooid','mislukt')),
    foutmelding         text
);

CREATE TABLE IF NOT EXISTS klant_sync_errors (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    sync_run_id     uuid NOT NULL REFERENCES klant_sync_runs(id) ON DELETE CASCADE,
    tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    bron_systeem    text NOT NULL,
    record_id       text NOT NULL,
    foutmelding     text NOT NULL,
    pogingen        integer NOT NULL DEFAULT 1,
    opgelost        boolean NOT NULL DEFAULT false,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_sync_runs_tenant ON klant_sync_runs (tenant_id, gestart_op DESC);
CREATE INDEX IF NOT EXISTS idx_sync_errors_run ON klant_sync_errors (sync_run_id);

-- RLS voor sync tabellen
ALTER TABLE klant_sync_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE klant_sync_errors ENABLE ROW LEVEL SECURITY;

CREATE POLICY "sync_runs_tenant" ON klant_sync_runs
    FOR ALL USING (tenant_id = my_tenant_id());

CREATE POLICY "sync_errors_tenant" ON klant_sync_errors
    FOR ALL USING (tenant_id = my_tenant_id());

GRANT SELECT, INSERT, UPDATE ON klant_sync_runs TO authenticated;
GRANT SELECT, INSERT, UPDATE ON klant_sync_errors TO authenticated;

-- ── WBS 1A.5.6: Data-retentie cleanup (soft-delete trigger) ─────────────────
-- Hard-delete records inactive for > 30 days (run via pg_cron or n8n)
-- pg_cron job (add manually after enabling pg_cron extension):
-- SELECT cron.schedule('cleanup-inactive-docs', '0 3 * * *',
--   $$DELETE FROM klant_systeem_documents
--     WHERE actief = false
--     AND gesynchroniseerd_op < now() - interval '30 days'$$);
