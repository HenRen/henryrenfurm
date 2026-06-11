-- ============================================================
-- AI ONE — Seed Data (development only)
-- Creates 2 tenants and 2 test users to verify RLS isolation.
-- Run AFTER 001_initial_schema.sql.
-- ============================================================

-- NOTE: In Supabase, users must be created via the Auth API or
-- the dashboard. This seed creates tenant rows for manual testing.
-- Use the Supabase dashboard to create auth users, then update
-- the profiles table to link them to these tenants.

-- Test Tenant A
insert into public.tenants (id, name, slug, stripe_status)
values (
    '00000000-0000-0000-0000-000000000001',
    'Acme BV',
    'acme-bv',
    'active'
) on conflict (id) do nothing;

-- Test Tenant B
insert into public.tenants (id, name, slug, stripe_status)
values (
    '00000000-0000-0000-0000-000000000002',
    'Demo Corp',
    'demo-corp',
    'trialing'
) on conflict (id) do nothing;

-- ── Verification queries ──────────────────────────────────────
-- After creating test users via Supabase dashboard and linking
-- them to tenants, run these queries to verify RLS isolation:

-- As user A: should return only Acme BV
-- select * from tenants;

-- As user B: should return only Demo Corp
-- select * from tenants;

-- As user A: should NOT see Demo Corp profiles (returns 0 rows)
-- select * from profiles where tenant_id = '00000000-0000-0000-0000-000000000002';
