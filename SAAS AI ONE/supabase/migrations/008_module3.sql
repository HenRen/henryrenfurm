-- WBS Module 3 — AI Procesautomatisering Platform
-- Tabellen: tenant_n8n_workspaces, workflow_runs, workflow_errors,
--           notifications, klacht_tickets, leads, onboarding_taken
-- Migration: 008_module3.sql

-- ══════════════════════════════════════════════════════════════════
-- 3.1.1 — Tenant n8n workspace metadata
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS tenant_n8n_workspaces (
  id                  uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id           uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  workspace_id        text NOT NULL,
  tenant_slug         text NOT NULL,
  templates_imported  int NOT NULL DEFAULT 0,
  activated_at        timestamptz NOT NULL DEFAULT now(),
  updated_at          timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id)
);

ALTER TABLE tenant_n8n_workspaces ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen workspace" ON tenant_n8n_workspaces
  FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Service schrijft workspace" ON tenant_n8n_workspaces
  FOR ALL WITH CHECK (true);

-- ══════════════════════════════════════════════════════════════════
-- 3.4.3 — Workflow run-teller (voor limiet-controle)
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS workflow_runs (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  workflow_id text NOT NULL,
  status      text NOT NULL DEFAULT 'success',
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_workflow_runs_tenant_month
  ON workflow_runs(tenant_id, created_at DESC);

ALTER TABLE workflow_runs ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen runs"    ON workflow_runs FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Service schrijft runs"      ON workflow_runs FOR INSERT WITH CHECK (true);

-- ══════════════════════════════════════════════════════════════════
-- 3.3.4 — Workflow fout-log + notificaties
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS workflow_errors (
  id            uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  workflow_id   text NOT NULL,
  workflow_name text NOT NULL,
  error_message text NOT NULL,
  execution_id  text,
  created_at    timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE workflow_errors ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen fouten" ON workflow_errors FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Service schrijft fouten"   ON workflow_errors FOR INSERT WITH CHECK (true);

CREATE TABLE IF NOT EXISTS notifications (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  type        text NOT NULL DEFAULT 'info',
  title       text NOT NULL,
  message     text,
  read        boolean NOT NULL DEFAULT false,
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_notifications_tenant_unread
  ON notifications(tenant_id, read, created_at DESC);

ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen notificaties" ON notifications FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Tenant markeert gelezen"         ON notifications FOR UPDATE USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Service schrijft notificaties"   ON notifications FOR INSERT WITH CHECK (true);

-- ══════════════════════════════════════════════════════════════════
-- 3.2.2 — Klacht tickets (klachtenafhandeling template)
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS klacht_tickets (
  id           uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id    uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  inzender     text NOT NULL,
  bericht      text NOT NULL,
  urgentie     text NOT NULL DEFAULT 'laag' CHECK (urgentie IN ('hoog', 'midden', 'laag')),
  categorie    text,
  samenvatting text,
  status       text NOT NULL DEFAULT 'nieuw',
  created_at   timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE klacht_tickets ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen tickets"  ON klacht_tickets FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Service schrijft tickets"    ON klacht_tickets FOR INSERT WITH CHECK (true);
CREATE POLICY "Tenant beheert tickets"      ON klacht_tickets FOR UPDATE USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

-- ══════════════════════════════════════════════════════════════════
-- 3.2.3 — Leads (lead-intake template)
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS leads (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  naam        text NOT NULL,
  bedrijf     text,
  email       text,
  score       int,
  prioriteit  text DEFAULT 'cold',
  created_at  timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE leads ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen leads"  ON leads FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Service schrijft leads"    ON leads FOR INSERT WITH CHECK (true);

-- ══════════════════════════════════════════════════════════════════
-- 3.2.5 — Onboarding taken (HR-onboarding template)
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS onboarding_taken (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  medewerker  text NOT NULL,
  taken       jsonb NOT NULL DEFAULT '[]',
  status      text NOT NULL DEFAULT 'actief',
  created_at  timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE onboarding_taken ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen onboarding" ON onboarding_taken FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Service schrijft onboarding"   ON onboarding_taken FOR INSERT WITH CHECK (true);

COMMENT ON TABLE tenant_n8n_workspaces IS 'Module 3 — n8n workspace metadata per tenant.';
COMMENT ON TABLE workflow_runs        IS 'Module 3 — Run-teller voor plan-limiet controle (3.4.3).';
COMMENT ON TABLE workflow_errors      IS 'Module 3 — Fout-log van mislukte workflow-executions (3.3.4).';
COMMENT ON TABLE notifications        IS 'Module 3 — In-app notificaties (workflow fouten, systeem alerts).';
COMMENT ON TABLE klacht_tickets       IS 'Module 3 — Klachten van klachtenafhandeling template (3.2.2).';
COMMENT ON TABLE leads                IS 'Module 3 — Leads van lead-intake template (3.2.3).';
COMMENT ON TABLE onboarding_taken     IS 'Module 3 — HR-onboarding taken van hr-onboarding template (3.2.5).';
