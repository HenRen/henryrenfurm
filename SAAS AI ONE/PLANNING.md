# PLANNING.md — AI ONE
Laatste update: 2026-06-12 02:00
Versie: 1.3.2

## Statistieken
- Totaal WBS-items: 20
- Voltooid: 20 (100%)
- In uitvoering: 0
- Resterend: 0
- Geschatte resterende uren: 0

## Huidige fase
Fase 0 — SaaS Fundament
Status: ✅ VOLTOOID
Gestart: 2026-06-11
Voltooid: 2026-06-11

## WBS Voortgang

### MODULE 0 — SaaS Fundament

| WBS-code | Taak | Status | Uren besteed | Datum voltooid | Opmerkingen |
|----------|------|--------|--------------|----------------|-------------|
| 0.1.1 | Repository structuur & project initialisatie | ✅ Voltooid | 0.5u | 2026-06-11 | Directorystructuur, .env.example, docker-compose.yml |
| 0.1.2 | Supabase setup: schema, tenants tabel, RLS basis | ✅ Voltooid | 1u | 2026-06-11 | tenants, profiles, RLS, pgvector, auto-profile trigger |
| 0.1.3 | Next.js 14 frontend initialiseren + Tailwind + Supabase client | ✅ Voltooid | 1u | 2026-06-11 | package.json, tsconfig, Tailwind, Supabase clients (browser+server), DB types, middleware |
| 0.2.1 | FastAPI project initialiseren + auth middleware + health endpoint | ✅ Voltooid | 1u | 2026-06-11 | FastAPI app, CORS, JWT auth dep., Supabase client, health endpoint, 4 pytest tests groen |
| 0.2.2 | Multi-tenant middleware: tenant_id extractie uit JWT | ✅ Voltooid | 0.5u | 2026-06-11 | TenantContext, get_current_tenant, CurrentTenant alias, 7 pytest tests groen (11 totaal) |
| 0.3.1 | Supabase Auth integratie (login/register pagina's) | ✅ Voltooid | 1u | 2026-06-11 | login/register forms, Server Actions, email callback route, check-email pagina, TS clean |
| 0.3.2 | Onboarding flow: tenant aanmaken na registratie | ✅ Voltooid | 1u | 2026-06-11 | /onboarding page, WorkspaceForm, setupWorkspace Server Action, slug utility, al-onboarded redirect |
| 0.3.3 | Dashboard layout + protected routes | ✅ Voltooid | 1u | 2026-06-11 | sidebar, header, nav-link (active state), dashboard overview page, getAuthenticatedUser() utility |
| 0.4.1 | Stripe checkout: subscription aanmaken | ✅ Voltooid | 1.5u | 2026-06-11 | POST /api/v1/billing/checkout, Stripe customer aanmaken, pricing pagina, UpgradeButton, success/cancel pages, 16 tests groen |
| 0.4.2 | Stripe webhook: status updaten in Supabase | ✅ Voltooid | 1u | 2026-06-11 | POST /api/v1/billing/webhook, Stripe sig. verificatie, 4 event types, customer lookup fallback, 9 tests (25 totaal groen) |
| 0.4.3 | Subscription gating: toegang op basis van stripe_status | ✅ Voltooid | 0.5u | 2026-06-11 | isSubscriptionActive(), UpgradePrompt, SubscriptionGate (Server Component), sidebar badge verbeterd, dashboard statuskaart, TS 0 errors |
| 0.5.1 | Vercel configuratie frontend | ✅ Voltooid | 1u | 2026-06-11 | vercel.json (security headers), next.config.mjs (poweredByHeader: false, backend proxy rewrite), React 19 + Next.js 15 upgrade, next build ✓, docs/deployment.md |
| 0.5.2 | Railway/Render configuratie backend | ✅ Voltooid | 0.5u | 2026-06-11 | Dockerfile (productie, non-root, gunicorn), .dockerignore, railway.toml, render.yaml, ALLOWED_ORIGINS_EXTRA env var, gunicorn in requirements.txt, docs/deployment.md uitgebreid |
| 0.6.1 | GitHub Actions CI pipeline | ✅ Voltooid | 0.25u | 2026-06-11 | .github/workflows/ci.yml: frontend (tsc + next build) + backend (pytest), concurrency cancel, Node 20 + Python 3.11 |
| 0.6.2 | Fase 0 afsluiting + production readiness | ✅ Voltooid | 0.25u | 2026-06-11 | docs/production-readiness.md checklist, PLANNING.md fase gesloten, README.md Module 0 = 100% |

### MODULE 1 — Bedrijfsassistent

| WBS-code | Taak | Status | Uren besteed | Datum voltooid | Opmerkingen |
|----------|------|--------|--------------|----------------|-------------|
| 1.1.1 | DB schema: conversations + messages tabellen + RLS | ✅ Voltooid | 0.5u | 2026-06-12 | 002_chat_schema.sql: conversations (tenant+profile FK, updated_at trigger), messages (role check, tenant_id denorm.), 4+3 RLS policies, database.ts uitgebreid, TS 0 errors |
| 1.2.1 | Backend: POST /api/v1/chat/completions (GPT-4o, SSE streaming) | ✅ Voltooid | 1u | 2026-06-12 | AsyncOpenAI streaming, conversation aanmaken, messages persisteren, 5 pytest-tests groen |
| 1.2.2 | Backend: conversation CRUD (list / get / delete) | ✅ Voltooid | 0.5u | 2026-06-12 | GET list + GET detail + DELETE, 6 pytest-tests, 36 totaal groen |
| 1.3.1 | Frontend: chat UI (streaming weergave, invoerveld, SubscriptionGate) | ✅ Voltooid | 1u | 2026-06-12 | ChatInterface (client), MessageBubble, ChatInput, /dashboard/assistent page, SubscriptionGate, next build ✓ |
| 1.3.2 | Frontend: gesprekken sidebar (lijst, nieuw gesprek, verwijderen) | ✅ Voltooid | 0.5u | 2026-06-12 | ConversationSidebar, URL-state navigatie (?id=), optimistic delete, TS 0 errors |

### MODULE 2 — Kennisbank
*(Gepland na goedkeuring Module 1)*

### MODULE 3 — Procesautomatisering
*(Gepland na goedkeuring Module 1)*

## Fasegrenzen & goedkeuringen

| Fase | Voltooid op | Goedgekeurd door | Goedgekeurd op | Notities |
|------|-------------|------------------|----------------|----------|
| Fase 0 | 2026-06-11 | — | — | 15/15 items voltooid. Wachten op stakeholder-goedkeuring voor Module 1. |

## Bekende openstaande punten
- Supabase project URL en keys nog niet ingevuld (wachten op provisioning)
- Stripe price IDs nog niet bekend (wachten op Stripe dashboard setup)
- Backend draait op Python 3.9 (systeem Python) — vereist `Optional[X]` in plaats van `X | None`; dit is gedocumenteerd in ADR tabel
- Docker daemon niet beschikbaar in lokale omgeving — productie-Dockerfile niet lokaal getest; syntax correct, gebaseerd op werkende Dockerfile.dev

## Architectuurbeslissingen (ADR)

| Datum | Beslissing | Alternatieven overwogen | Reden keuze |
|-------|-----------|------------------------|-------------|
| 2026-06-11 | FastAPI (Python) voor backend | Node.js/Express, Bun | Python ecosysteem voor AI/ML integraties (LangChain, OpenAI SDK) |
| 2026-06-11 | Supabase voor database + auth | Firebase, PlanetScale, zelf-hosted Postgres | Ingebouwde RLS, auth, realtime + pgvector voor RAG |
| 2026-06-11 | n8n voor procesautomatisering | Zapier, Make, zelfgebouwde orchestrator | Self-hostable, gratis voor eigen gebruik, visuele editor |
| 2026-06-11 | Optional[X] i.p.v. X \| None in Python | X \| None union syntax | Systeem Python is 3.9; union pipe syntax vereist 3.10+. Docker container gebruikt 3.11 |
| 2026-06-11 | `as never` cast op supabase .update() | @ts-expect-error, gegenereerde types | supabase-js v2 lost .update() parameter op als `never` bij handgeschreven types. Runtime correct. Fix: `supabase gen types typescript` na provisioning Supabase project |
| 2026-06-11 | Next.js 15 + React 19 upgrade | bij Next.js 14 blijven | `useActionState` is React 19 API — niet beschikbaar in React 18. Next.js 14.2 bundelt React 18. Upgrade noodzakelijk voor productiebuild |
| 2026-06-11 | next.config.mjs i.p.v. next.config.ts | .ts config | Next.js 14/15 ondersteunt geen TypeScript config-bestand; gebruik .mjs met JSDoc @type annotatie |
