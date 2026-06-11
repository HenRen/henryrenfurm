-- WBS 2.1.1 — Module 2: Kennisbank Zoeksysteem
-- Tabellen: knowledge_categories, knowledge_items (FTS+pgvector+RLS),
--           knowledge_item_versions (audit trail), search_logs (analytics)
-- Migration: 007_kennisbank.sql

-- ══════════════════════════════════════════════════════════════════
-- 2.1.5 — Categoriestructuur (tenant definieert eigen categorieën)
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS knowledge_categories (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  name        text NOT NULL,
  slug        text NOT NULL,
  description text,
  parent_id   uuid REFERENCES knowledge_categories(id) ON DELETE SET NULL,
  sort_order  int NOT NULL DEFAULT 0,
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, slug)
);

CREATE INDEX IF NOT EXISTS idx_knowledge_categories_tenant
  ON knowledge_categories(tenant_id);

ALTER TABLE knowledge_categories ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Tenant leest eigen categorieën"
  ON knowledge_categories FOR SELECT
  USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

CREATE POLICY "Tenant beheert eigen categorieën"
  ON knowledge_categories FOR ALL
  USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid)
  WITH CHECK (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

-- ══════════════════════════════════════════════════════════════════
-- 2.1.1 — Kennisbank artikelen (FTS + pgvector + status + RLS)
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS knowledge_items (
  id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  category_id     uuid REFERENCES knowledge_categories(id) ON DELETE SET NULL,

  -- Content
  title           text NOT NULL,
  slug            text NOT NULL,
  body            text NOT NULL,                 -- HTML rich-text (Tiptap)
  body_plain      text NOT NULL DEFAULT '',      -- Gestripte tekst voor FTS

  -- 2.2.4 Publicatiestatus
  status          text NOT NULL DEFAULT 'concept'
                  CHECK (status IN ('concept', 'gepubliceerd', 'gearchiveerd')),

  -- 2.1.4 Auto-tags (via GPT-4o-mini)
  tags            text[] NOT NULL DEFAULT '{}',

  -- pgvector embedding van body_plain (nomic-embed-text → 768 dims)
  embedding       vector(768),

  -- FTS (Dutch, tsvector)
  fts             tsvector GENERATED ALWAYS AS (
                    to_tsvector('dutch', coalesce(title, '') || ' ' || coalesce(body_plain, ''))
                  ) STORED,

  -- Metadata
  author_id       uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  views           int NOT NULL DEFAULT 0,
  version         int NOT NULL DEFAULT 1,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now(),

  UNIQUE (tenant_id, slug)
);

-- Indexen
CREATE INDEX IF NOT EXISTS idx_knowledge_items_tenant
  ON knowledge_items(tenant_id);

CREATE INDEX IF NOT EXISTS idx_knowledge_items_category
  ON knowledge_items(category_id);

CREATE INDEX IF NOT EXISTS idx_knowledge_items_status
  ON knowledge_items(tenant_id, status);

CREATE INDEX IF NOT EXISTS idx_knowledge_items_fts
  ON knowledge_items USING gin(fts);

CREATE INDEX IF NOT EXISTS idx_knowledge_items_embedding
  ON knowledge_items USING ivfflat (embedding vector_cosine_ops)
  WITH (lists = 100);

-- RLS
ALTER TABLE knowledge_items ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Tenant leest eigen gepubliceerde items"
  ON knowledge_items FOR SELECT
  USING (
    tenant_id = (auth.jwt() ->> 'tenant_id')::uuid
    AND status = 'gepubliceerd'
  );

CREATE POLICY "Auteur leest eigen concept-items"
  ON knowledge_items FOR SELECT
  USING (
    tenant_id = (auth.jwt() ->> 'tenant_id')::uuid
    AND author_id = auth.uid()
  );

CREATE POLICY "Tenant beheert eigen items"
  ON knowledge_items FOR ALL
  USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid)
  WITH CHECK (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

-- ══════════════════════════════════════════════════════════════════
-- 2.2.3 — Versiegeschiedenis per artikel
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS knowledge_item_versions (
  id          uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  item_id     uuid NOT NULL REFERENCES knowledge_items(id) ON DELETE CASCADE,
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  version     int NOT NULL,
  title       text NOT NULL,
  body        text NOT NULL,
  tags        text[] NOT NULL DEFAULT '{}',
  status      text NOT NULL,
  author_id   uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_knowledge_versions_item
  ON knowledge_item_versions(item_id, version DESC);

ALTER TABLE knowledge_item_versions ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Tenant leest eigen versies"
  ON knowledge_item_versions FOR SELECT
  USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

CREATE POLICY "Service schrijft versies"
  ON knowledge_item_versions FOR INSERT WITH CHECK (true);

-- ══════════════════════════════════════════════════════════════════
-- 2.4.1/2.4.3 — Zoeklog (analytics + zero-result export)
-- ══════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS search_logs (
  id            uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  query         text NOT NULL,
  result_count  int NOT NULL DEFAULT 0,
  tags_filter   text[],
  category_id   uuid,
  user_id       uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_search_logs_tenant_created
  ON search_logs(tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_search_logs_zero_results
  ON search_logs(tenant_id, result_count)
  WHERE result_count = 0;

ALTER TABLE search_logs ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Service schrijft search-logs"
  ON search_logs FOR INSERT WITH CHECK (true);

CREATE POLICY "Admin leest search-logs"
  ON search_logs FOR SELECT
  USING (tenant_id = (auth.jwt() ->> 'tenant_id')::uuid);

-- ══════════════════════════════════════════════════════════════════
-- 2.1.2 — Hybride search RPC (vector + FTS gecombineerd)
-- ══════════════════════════════════════════════════════════════════

CREATE OR REPLACE FUNCTION search_knowledge_items(
  p_tenant_id       uuid,
  p_query_embedding vector(768),
  p_query_text      text,
  p_limit           int DEFAULT 10,
  p_category_id     uuid DEFAULT NULL,
  p_tags            text[] DEFAULT NULL,
  p_vector_weight   float DEFAULT 0.7,   -- gewicht vector similarity
  p_fts_weight      float DEFAULT 0.3    -- gewicht full-text rank
)
RETURNS TABLE (
  id              uuid,
  title           text,
  slug            text,
  body_plain      text,
  tags            text[],
  category_id     uuid,
  views           int,
  version         int,
  created_at      timestamptz,
  updated_at      timestamptz,
  combined_score  float
)
LANGUAGE sql STABLE
AS $$
  SELECT
    ki.id,
    ki.title,
    ki.slug,
    ki.body_plain,
    ki.tags,
    ki.category_id,
    ki.views,
    ki.version,
    ki.created_at,
    ki.updated_at,
    (
      p_vector_weight * (1 - (ki.embedding <=> p_query_embedding))
      + p_fts_weight  * ts_rank_cd(ki.fts, plainto_tsquery('dutch', p_query_text))
    ) AS combined_score
  FROM knowledge_items ki
  WHERE
    ki.tenant_id = p_tenant_id
    AND ki.status = 'gepubliceerd'
    AND ki.embedding IS NOT NULL
    AND (p_category_id IS NULL OR ki.category_id = p_category_id)
    AND (p_tags IS NULL      OR ki.tags && p_tags)
  ORDER BY combined_score DESC
  LIMIT p_limit;
$$;

-- Retentieopruiming zoeklogs (90 dagen)
-- SELECT cron.schedule('search_logs_cleanup', '0 3 * * *',
--   $$ DELETE FROM search_logs WHERE created_at < NOW() - INTERVAL '90 days'; $$);

COMMENT ON TABLE knowledge_items IS
  'Module 2 — Kennisbank artikelen. '
  'Hybride zoekindex: pgvector (cosine) + FTS Dutch tsvector. '
  'RLS op tenant_id + status.';

COMMENT ON TABLE knowledge_categories IS
  'Module 2 — Tenant-specifieke categorieboom voor de kennisbank.';

COMMENT ON TABLE search_logs IS
  'Module 2 — Zoeklogging voor analytics (meest gezochte termen, zero-result queries).';

COMMENT ON FUNCTION search_knowledge_items IS
  'WBS 2.1.2 — Hybride zoekfunctie: gewogen combinatie van vector-similarity '
  'en Dutch full-text rank. Filtert op tenant_id, status=gepubliceerd, category, tags.';
