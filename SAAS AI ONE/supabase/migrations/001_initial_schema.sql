-- ============================================================
-- AI ONE — Migration 001: Initial Schema
-- Multi-tenant fundament: tenants, profiles, RLS, triggers
-- ============================================================

-- ── Extensions ───────────────────────────────────────────────
create extension if not exists "uuid-ossp";
create extension if not exists "vector";          -- pgvector (Module 2: RAG)

-- ── Tenants ──────────────────────────────────────────────────
-- Each paying customer/organisation is a tenant.
-- stripe_status controls access to the platform.
create table if not exists public.tenants (
    id                      uuid primary key default uuid_generate_v4(),
    name                    text not null,
    slug                    text not null unique,           -- URL-safe identifier
    stripe_customer_id      text unique,
    stripe_subscription_id  text unique,
    stripe_status           text not null default 'trialing'
                            check (stripe_status in (
                                'trialing', 'active', 'past_due',
                                'canceled', 'incomplete', 'inactive'
                            )),
    trial_ends_at           timestamptz,
    created_at              timestamptz not null default now(),
    updated_at              timestamptz not null default now()
);

comment on table public.tenants is
    'One row per paying customer / organisation. stripe_status controls feature access.';

-- ── Profiles ─────────────────────────────────────────────────
-- Extends auth.users with tenant membership and role.
-- One user can only belong to one tenant (simplified model).
create table if not exists public.profiles (
    id          uuid primary key references auth.users(id) on delete cascade,
    tenant_id   uuid not null references public.tenants(id) on delete cascade,
    role        text not null default 'member'
                check (role in ('owner', 'admin', 'member')),
    full_name   text,
    avatar_url  text,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now()
);

comment on table public.profiles is
    'Extends auth.users with tenant membership and role. tenant_id is authoritative.';

create index if not exists profiles_tenant_id_idx on public.profiles(tenant_id);

-- ── Updated_at trigger function ──────────────────────────────
create or replace function public.set_updated_at()
returns trigger language plpgsql as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

create trigger tenants_updated_at
    before update on public.tenants
    for each row execute function public.set_updated_at();

create trigger profiles_updated_at
    before update on public.profiles
    for each row execute function public.set_updated_at();

-- ── Auto-create profile on signup ────────────────────────────
-- When a user signs up via Supabase Auth, create a profile row.
-- tenant_id is set during onboarding (WBS 0.3.2) via update.
-- We use a placeholder tenant to satisfy the NOT NULL constraint;
-- the onboarding flow replaces this immediately.
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public as $$
declare
    v_tenant_id uuid;
    v_full_name text;
begin
    -- Extract full_name from metadata if provided
    v_full_name := new.raw_user_meta_data ->> 'full_name';

    -- Create a new tenant for this user (owner role)
    -- The tenant name and slug will be updated during onboarding (WBS 0.3.2)
    insert into public.tenants (name, slug, stripe_status)
    values (
        coalesce(v_full_name, 'New Workspace'),
        'tenant-' || substr(new.id::text, 1, 8),
        'trialing'
    )
    returning id into v_tenant_id;

    -- Create profile linked to the new tenant
    insert into public.profiles (id, tenant_id, role, full_name)
    values (new.id, v_tenant_id, 'owner', v_full_name);

    return new;
end;
$$;

create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_user();

-- ── Row Level Security ────────────────────────────────────────

alter table public.tenants  enable row level security;
alter table public.profiles enable row level security;

-- Helper function: get the tenant_id of the current user.
-- Used in all RLS policies — extracts from profiles, not JWT claim,
-- because Supabase does not expose custom JWT claims by default.
create or replace function public.my_tenant_id()
returns uuid language sql stable security definer set search_path = public as $$
    select tenant_id from public.profiles where id = auth.uid()
$$;

-- Helper function: check if the current tenant has an active subscription.
create or replace function public.tenant_is_active()
returns boolean language sql stable security definer set search_path = public as $$
    select exists (
        select 1 from public.tenants
        where id = public.my_tenant_id()
        and stripe_status in ('active', 'trialing')
    )
$$;

-- ── Tenants policies ─────────────────────────────────────────

-- Users can read their own tenant
create policy "tenants: members can view own tenant"
    on public.tenants for select
    using (id = public.my_tenant_id());

-- Only owner can update tenant settings
create policy "tenants: owner can update own tenant"
    on public.tenants for update
    using (
        id = public.my_tenant_id()
        and exists (
            select 1 from public.profiles
            where id = auth.uid() and role = 'owner'
        )
    );

-- ── Profiles policies ────────────────────────────────────────

-- Users can see all profiles within their tenant
create policy "profiles: members can view own tenant profiles"
    on public.profiles for select
    using (tenant_id = public.my_tenant_id());

-- Users can update their own profile
create policy "profiles: users can update own profile"
    on public.profiles for update
    using (id = auth.uid());

-- Service role can insert profiles (used by handle_new_user trigger)
-- No explicit insert policy needed — trigger runs as security definer

-- ── Grant permissions ─────────────────────────────────────────
grant usage on schema public to anon, authenticated;
grant select, insert, update on public.tenants  to authenticated;
grant select, insert, update on public.profiles to authenticated;
