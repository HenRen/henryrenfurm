-- WBS 1A.8.1–1A.8.2 — klant_systeem_config + klant_api_usage
-- Stores encrypted source-system credentials per tenant

CREATE TABLE IF NOT EXISTS klant_systeem_config (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id               uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    source_system           text NOT NULL CHECK (source_system IN ('exact_online','afas','m365','sql','api')),
    label                   text,
    credentials_encrypted   text NOT NULL,   -- base64(AES-256-GCM(json credentials))
    enabled                 boolean NOT NULL DEFAULT true,
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now()
);

-- Only one active config per (tenant, source_system) — allow multiple for sql/api
CREATE INDEX IF NOT EXISTS idx_systeem_config_tenant
    ON klant_systeem_config (tenant_id, source_system, enabled);

ALTER TABLE klant_systeem_config ENABLE ROW LEVEL SECURITY;

CREATE POLICY "systeem_config_tenant_all" ON klant_systeem_config
    FOR ALL USING (tenant_id = my_tenant_id());

GRANT SELECT, INSERT, UPDATE, DELETE ON klant_systeem_config TO authenticated;

-- updated_at trigger
CREATE TRIGGER systeem_config_updated_at
    BEFORE UPDATE ON klant_systeem_config
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ── API usage tracking (WBS 1A.7.5 rate limiter) ────────────────
CREATE TABLE IF NOT EXISTS klant_api_usage (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    source_system   text NOT NULL,
    dag             date NOT NULL DEFAULT CURRENT_DATE,
    request_count   integer NOT NULL DEFAULT 0,
    UNIQUE (tenant_id, source_system, dag)
);

CREATE INDEX IF NOT EXISTS idx_api_usage_tenant_dag
    ON klant_api_usage (tenant_id, source_system, dag);

ALTER TABLE klant_api_usage ENABLE ROW LEVEL SECURITY;

CREATE POLICY "api_usage_tenant_all" ON klant_api_usage
    FOR ALL USING (tenant_id = my_tenant_id());

GRANT SELECT, INSERT, UPDATE ON klant_api_usage TO authenticated;
