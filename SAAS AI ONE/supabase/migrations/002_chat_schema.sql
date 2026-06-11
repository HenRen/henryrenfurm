-- ============================================================
-- AI ONE — Migration 002: Chat Schema (Module 1: Bedrijfsassistent)
-- conversations + messages, tenant-isolated via RLS
-- ============================================================

-- ── Conversations ─────────────────────────────────────────────
-- One row per chat session. Scoped to a tenant + profile.
create table if not exists public.conversations (
    id          uuid primary key default uuid_generate_v4(),
    tenant_id   uuid not null references public.tenants(id)  on delete cascade,
    profile_id  uuid not null references public.profiles(id) on delete cascade,
    title       text not null default 'Nieuw gesprek',
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now()
);

comment on table public.conversations is
    'Chat sessions per tenant/user. Title is auto-set from the first user message.';

create index if not exists conversations_tenant_id_idx  on public.conversations(tenant_id);
create index if not exists conversations_profile_id_idx on public.conversations(profile_id);
create index if not exists conversations_updated_at_idx on public.conversations(updated_at desc);

create trigger conversations_updated_at
    before update on public.conversations
    for each row execute function public.set_updated_at();

-- ── Messages ──────────────────────────────────────────────────
-- One row per chat turn. tenant_id is denormalised here so that
-- RLS can filter directly without a JOIN through conversations.
create table if not exists public.messages (
    id                  uuid primary key default uuid_generate_v4(),
    conversation_id     uuid not null references public.conversations(id) on delete cascade,
    tenant_id           uuid not null references public.tenants(id) on delete cascade,
    role                text not null check (role in ('user', 'assistant', 'system')),
    content             text not null,
    created_at          timestamptz not null default now()
);

comment on table public.messages is
    'Individual chat turns. tenant_id is denormalised for efficient RLS.';

create index if not exists messages_conversation_id_idx on public.messages(conversation_id);
create index if not exists messages_tenant_id_idx       on public.messages(tenant_id);
create index if not exists messages_created_at_idx      on public.messages(created_at);

-- ── Row Level Security ────────────────────────────────────────

alter table public.conversations enable row level security;
alter table public.messages       enable row level security;

-- Conversations: all CRUD scoped to the user's tenant
create policy "conversations: members can view own tenant"
    on public.conversations for select
    using (tenant_id = public.my_tenant_id());

create policy "conversations: members can insert"
    on public.conversations for insert
    with check (tenant_id = public.my_tenant_id());

create policy "conversations: members can update own"
    on public.conversations for update
    using (tenant_id = public.my_tenant_id());

create policy "conversations: members can delete own"
    on public.conversations for delete
    using (tenant_id = public.my_tenant_id());

-- Messages: SELECT + INSERT + DELETE scoped to tenant
-- (messages are never updated — immutable append-only log)
create policy "messages: members can view own tenant"
    on public.messages for select
    using (tenant_id = public.my_tenant_id());

create policy "messages: members can insert"
    on public.messages for insert
    with check (tenant_id = public.my_tenant_id());

create policy "messages: members can delete own"
    on public.messages for delete
    using (tenant_id = public.my_tenant_id());

-- ── Grant permissions ─────────────────────────────────────────
grant select, insert, update, delete on public.conversations to authenticated;
grant select, insert, delete         on public.messages       to authenticated;
