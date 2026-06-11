-- WBS 1A.12.1 + 1A.12.2 — Monitoring tabellen: ollama_metrics + rag_metrics
-- Migration: 006_monitoring.sql

-- ══════════════════════════════════════════════════════════════════
-- 1A.12.1 — Ollama resource-monitor tabel
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS ollama_metrics (
  id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  collected_at    timestamptz NOT NULL DEFAULT now(),
  ollama_ok       boolean NOT NULL DEFAULT false,
  active_models   text[] NOT NULL DEFAULT '{}',
  cpu_percent     numeric(5,2),
  ram_total_gb    numeric(8,2),
  ram_used_gb     numeric(8,2),
  ram_percent     numeric(5,2),
  vram_used_mb    numeric(10,2)          -- NULL als geen NVIDIA GPU
);

-- Metrics ouder dan 30 dagen automatisch verwijderen (pg_cron)
-- SELECT cron.schedule('ollama_metrics_cleanup', '0 4 * * *',
--   $$ DELETE FROM ollama_metrics WHERE collected_at < NOW() - INTERVAL '30 days'; $$
-- );

-- Index voor tijdreeks-queries
CREATE INDEX IF NOT EXISTS idx_ollama_metrics_collected
  ON ollama_metrics(collected_at DESC);

-- RLS: alleen service-rol (backend daemon) schrijft; platform-admin leest
ALTER TABLE ollama_metrics ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Service schrijft ollama-metrics"
  ON ollama_metrics FOR INSERT WITH CHECK (true);

CREATE POLICY "Admin leest ollama-metrics"
  ON ollama_metrics FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM profiles
      WHERE id = auth.uid() AND role IN ('admin', 'owner')
    )
  );

-- ══════════════════════════════════════════════════════════════════
-- 1A.12.2 — RAG kwaliteitsmetrics tabel
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS rag_metrics (
  id                    uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id             uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  query_mode            text NOT NULL,          -- 'documenten'|'klant_systemen'|'beide'
  chunks_retrieved      int NOT NULL DEFAULT 0,
  chunks_used           int NOT NULL DEFAULT 0,
  top_similarity_score  numeric(6,4) NOT NULL DEFAULT 0,
  avg_similarity_score  numeric(6,4) NOT NULL DEFAULT 0,
  latency_ms            int NOT NULL DEFAULT 0,
  provider_used         text NOT NULL DEFAULT 'unknown', -- 'ollama'|'openai'
  answer_found          boolean NOT NULL DEFAULT false,
  bron_systemen         text[] NOT NULL DEFAULT '{}',
  created_at            timestamptz NOT NULL DEFAULT now()
);

-- Metrics ouder dan 90 dagen verwijderen
-- SELECT cron.schedule('rag_metrics_cleanup', '0 4 * * *',
--   $$ DELETE FROM rag_metrics WHERE created_at < NOW() - INTERVAL '90 days'; $$
-- );

CREATE INDEX IF NOT EXISTS idx_rag_metrics_tenant_created
  ON rag_metrics(tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_rag_metrics_created
  ON rag_metrics(created_at DESC);

ALTER TABLE rag_metrics ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Service schrijft rag-metrics"
  ON rag_metrics FOR INSERT WITH CHECK (true);

CREATE POLICY "Admin leest rag-metrics"
  ON rag_metrics FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM profiles
      WHERE id = auth.uid() AND role IN ('admin', 'owner')
    )
  );

COMMENT ON TABLE ollama_metrics IS
  'Tijdreeks van Ollama resource-gebruik (CPU/RAM/VRAM). '
  'Elke 60 seconden gevuld door OllamaMetricsCollector daemon.';

COMMENT ON TABLE rag_metrics IS
  'RAG-kwaliteitsmetrics per query: latentie, similarity scores, chunk-gebruik. '
  'Gevuld via RagMetricsTimer context manager na elke RAG-aanroep.';
