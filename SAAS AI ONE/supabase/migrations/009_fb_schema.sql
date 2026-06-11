-- WBS 4.1.1 — Module 4: AI Functioneel Beheer-as-a-Service
-- Tabellen: fb_projecten, fb_items, fb_item_versies, fb_templates,
--           fb_verzoeken, fb_connectors, fb_usage
-- Migration: 009_fb_schema.sql

-- ══════════════════════════════════════════════════════════════════
-- Projecten per tenant
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS fb_projecten (
  id            uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  naam          text NOT NULL,
  omschrijving  text,
  status        text NOT NULL DEFAULT 'actief'
                CHECK (status IN ('actief', 'gearchiveerd', 'concept')),
  jira_project  text,                    -- Jira project key (b.v. 'PROJ')
  ado_project   text,                    -- Azure DevOps project naam
  confluence_space text,                 -- Confluence space key
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_fb_projecten_tenant
  ON fb_projecten(tenant_id, status);

ALTER TABLE fb_projecten ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen projecten" ON fb_projecten
  FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Tenant beheert projecten"     ON fb_projecten
  FOR ALL   USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid)
  WITH CHECK (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

-- ══════════════════════════════════════════════════════════════════
-- FB-items: user stories, requirements, testcases, procesbeschrijvingen
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS fb_items (
  id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  project_id      uuid NOT NULL REFERENCES fb_projecten(id) ON DELETE CASCADE,

  type            text NOT NULL
                  CHECK (type IN ('user_story','requirement','testcase',
                                  'acceptatiecriterium','procesbeschrijving',
                                  'impactanalyse')),
  titel           text NOT NULL,
  inhoud          text NOT NULL,                 -- AI-gegenereerde / bewerkte tekst
  inhoud_html     text,                          -- Optioneel rich-text variant

  -- Status
  status          text NOT NULL DEFAULT 'concept'
                  CHECK (status IN ('concept','review','geaccepteerd',
                                    'afgekeurd','gearchiveerd')),
  prioriteit      text DEFAULT 'medium'
                  CHECK (prioriteit IN ('kritiek','hoog','medium','laag')),

  -- AI metadata
  ai_model        text,                          -- 'gpt-4o' | 'ollama/llama3.2'
  kwaliteits_score numeric(3,1),                 -- 0.0–10.0, ingevuld door 4.1.9
  kwaliteits_feedback text,

  -- Externe koppeling
  jira_issue_key  text,                          -- b.v. 'PROJ-42'
  ado_work_item_id text,
  confluence_page_id text,

  -- Versie-beheer
  versie          int NOT NULL DEFAULT 1,
  author_id       uuid REFERENCES auth.users(id) ON DELETE SET NULL,

  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_fb_items_project
  ON fb_items(project_id, type, status);
CREATE INDEX IF NOT EXISTS idx_fb_items_tenant
  ON fb_items(tenant_id, created_at DESC);

ALTER TABLE fb_items ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen items" ON fb_items
  FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Tenant beheert items"     ON fb_items
  FOR ALL   USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid)
  WITH CHECK (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

-- ══════════════════════════════════════════════════════════════════
-- 4.1.8 — Versie-beheer per item
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS fb_item_versies (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  item_id     uuid NOT NULL REFERENCES fb_items(id) ON DELETE CASCADE,
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  versie      int NOT NULL,
  inhoud      text NOT NULL,
  ai_model    text,
  kwaliteits_score numeric(3,1),
  author_id   uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_fb_versies_item
  ON fb_item_versies(item_id, versie DESC);

ALTER TABLE fb_item_versies ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen versies" ON fb_item_versies
  FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Service schrijft versies"   ON fb_item_versies
  FOR INSERT WITH CHECK (true);

-- ══════════════════════════════════════════════════════════════════
-- 4.1.7 — FB-templates (klant definieert eigen opmaak/structuur)
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS fb_templates (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  naam        text NOT NULL,
  type        text NOT NULL,           -- koppeling aan fb_items.type
  inhoud      text NOT NULL,           -- template-tekst met {{variabelen}}
  is_default  boolean NOT NULL DEFAULT false,
  created_at  timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE fb_templates ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant beheert templates" ON fb_templates
  FOR ALL USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid)
  WITH CHECK   (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

-- ══════════════════════════════════════════════════════════════════
-- Verzoeken: input voor AI-generatie
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS fb_verzoeken (
  id            uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  project_id    uuid REFERENCES fb_projecten(id) ON DELETE SET NULL,
  omschrijving  text NOT NULL,          -- ruwe invoer van de gebruiker
  gewenste_typen text[] NOT NULL DEFAULT '{}',  -- ['user_story','requirement',...]
  status        text NOT NULL DEFAULT 'verwerkt'
                CHECK (status IN ('wacht','verwerkt','fout')),
  gegenereerde_items uuid[],            -- IDs van aangemaakte fb_items
  author_id     uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  created_at    timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE fb_verzoeken ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant beheert verzoeken" ON fb_verzoeken
  FOR ALL USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid)
  WITH CHECK   (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

-- ══════════════════════════════════════════════════════════════════
-- 4.2.x — Connector-configuratie per tenant
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS fb_connectors (
  id            uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  type          text NOT NULL CHECK (type IN ('jira','azure_devops','confluence')),
  base_url      text NOT NULL,
  auth_type     text NOT NULL CHECK (auth_type IN ('pat','oauth2','api_token')),
  -- Encrypted credentials (geserialiseerd als JSON, encrypted at rest via Supabase vault)
  credentials   jsonb NOT NULL DEFAULT '{}',
  actief        boolean NOT NULL DEFAULT true,
  getest_op     timestamptz,
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, type)
);

ALTER TABLE fb_connectors ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant beheert connectoren" ON fb_connectors
  FOR ALL USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid)
  WITH CHECK   (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

-- ══════════════════════════════════════════════════════════════════
-- 4.4.1 — Usage-teller voor plan-limieten
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS fb_usage (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  maand       text NOT NULL,            -- 'YYYY-MM'
  items_count int NOT NULL DEFAULT 0,
  updated_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, maand)
);

ALTER TABLE fb_usage ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Tenant leest eigen usage"  ON fb_usage FOR SELECT USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);
CREATE POLICY "Service schrijft usage"    ON fb_usage FOR ALL WITH CHECK (true);

-- Indexen voor performance
CREATE INDEX IF NOT EXISTS idx_fb_usage_tenant_maand ON fb_usage(tenant_id, maand DESC);

COMMENT ON TABLE fb_projecten     IS 'Module 4 — FB-projecten per tenant, koppeling met Jira/ADO/Confluence.';
COMMENT ON TABLE fb_items         IS 'Module 4 — AI-gegenereerde FB-items: user stories, requirements, testcases etc.';
COMMENT ON TABLE fb_item_versies  IS 'Module 4 — Versie-geschiedenis per FB-item (4.1.8).';
COMMENT ON TABLE fb_templates     IS 'Module 4 — Klant-specifieke FB-templates (4.1.7).';
COMMENT ON TABLE fb_verzoeken     IS 'Module 4 — Invoer-verzoeken voor AI-generatie.';
COMMENT ON TABLE fb_connectors    IS 'Module 4 — Connector-configuratie: Jira, Azure DevOps, Confluence.';
COMMENT ON TABLE fb_usage         IS 'Module 4 — Maandelijkse gebruiksteller voor plan-limieten (4.4.1).';
