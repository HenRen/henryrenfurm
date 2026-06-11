-- WBS 1A.11.3 + 1A.11.4 — AVG-compliance: data-retentie + audit-log
-- Migration: 005_avg_compliance.sql

-- ══════════════════════════════════════════════════════════════════
-- 1A.11.3 — Data-retentie: pg_cron verwijdert oude geïndexeerde data
-- ══════════════════════════════════════════════════════════════════

-- Voeg gesynchroniseerd_op kolom toe als die ontbreekt (idempotent)
ALTER TABLE klant_systeem_documents
  ADD COLUMN IF NOT EXISTS gesynchroniseerd_op timestamptz DEFAULT now();

-- pg_cron: dagelijks om 03:00 UTC verwijder records die 90 dagen niet gesynchroniseerd zijn
-- Activeer pg_cron in Supabase dashboard → Database → Extensions → pg_cron
-- Uncomment als pg_cron beschikbaar is:
-- SELECT cron.schedule(
--   'klant_docs_retentie_90d',
--   '0 3 * * *',
--   $$
--     DELETE FROM klant_systeem_documents
--     WHERE gesynchroniseerd_op < NOW() - INTERVAL '90 days'
--       AND deleted_at IS NULL;
--   $$
-- );

-- ══════════════════════════════════════════════════════════════════
-- 1A.11.4 — Audit-log tabel (AVG art. 30 verwerkingsregister)
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS klant_audit_log (
  id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  user_id         uuid NOT NULL,                     -- Supabase auth.users UUID
  query_mode      text NOT NULL,                     -- 'documenten'|'klant_systemen'|'beide'
  sources_consulted text[] NOT NULL DEFAULT '{}',    -- bronsystemen geraadpleegd
  chunks_used     int NOT NULL DEFAULT 0,
  answer_found    boolean NOT NULL DEFAULT false,
  latency_ms      int,                               -- optioneel, voor monitoring
  created_at      timestamptz NOT NULL DEFAULT now()
);

-- Index voor snel opzoeken per tenant (compliancerapport)
CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_created
  ON klant_audit_log(tenant_id, created_at DESC);

-- RLS: tenants zien alleen hun eigen audit-log
ALTER TABLE klant_audit_log ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Tenant leest eigen audit-log"
  ON klant_audit_log FOR SELECT
  USING (tenant_id = (
    SELECT tenant_id FROM profiles WHERE id = auth.uid()
  ));

-- Service-rol mag schrijven (FastAPI backend)
CREATE POLICY "Service schrijft audit-log"
  ON klant_audit_log FOR INSERT
  WITH CHECK (true);

-- ══════════════════════════════════════════════════════════════════
-- 1A.11.1 — Data-classificatie: metadata per bronsysteem
-- Opgeslagen als documentatie in Supabase comments
-- ══════════════════════════════════════════════════════════════════

COMMENT ON TABLE klant_audit_log IS
  'AVG art. 30 verwerkingsregister voor RAG-queries op klant-systeem-data. '
  'Query-tekst wordt NIET opgeslagen (minimalisatiebeginsel).';

COMMENT ON TABLE klant_systeem_documents IS
  'AVG-classificatie per bronsysteem: '
  'exact_online: debtor_name=PII, bedragen=niet-PII, BSN=hoog-risico; '
  'afas: employee_name=PII, salaris=hoog-risico; '
  'm365: e-mail=PII-mogelijk, sharepoint=laag-risico; '
  'sql/api: configureerbaar per tabel/kolom via klant_systeem_config.metadata';
