# AI ONE
> Multi-tenant SaaS platform met AI bedrijfsassistent, kennisbank en procesautomatisering.

**Status:** ✅ Module 0 + Module 1 voltooid | 20/20 WBS-items groen | Module 1A gepland (54 taken · ~84 uur)

## Inhoudsopgave
1. [Overzicht](#overzicht)
2. [Architectuur](#architectuur)
3. [Installatie](#installatie)
4. [Configuratie](#configuratie)
5. [Gebruik](#gebruik)
6. [API-documentatie](#api-documentatie)
7. [Deployment](#deployment)
8. [Wat is er gebouwd](#wat-is-er-gebouwd)
9. [Roadmap](#roadmap)

## Overzicht

AI ONE is een multi-tenant SaaS platform voor bedrijven die AI willen inzetten voor hun dagelijkse werkzaamheden. Het platform biedt een AI bedrijfsassistent, een kennisbank met documentzoekfunctionaliteit, en procesautomatisering via n8n workflows.

**Doelgroep:** MKB-bedrijven en teams die AI-tools willen gebruiken zonder technische kennis.
**Kernwaarde:** Alles-in-één AI werkplek — vragen stellen, documenten doorzoeken, processen automatiseren.

## Architectuur

```
AI ONE/
├── frontend/              # ✅ Next.js 14 + Tailwind — fundament klaar
│   ├── app/
│   │   ├── auth/             # ✅ login, register, callback, check-email
│   │   ├── onboarding/       # ✅ werkruimtenaam instellen
│   │   ├── dashboard/        # ✅ protected shell + overview pagina
│   │   └── (root)/           # homepage placeholder
│   ├── components/
│   │   ├── auth/             # LoginForm, RegisterForm
│   │   ├── billing/          # SubscriptionGate, UpgradePrompt, UpgradeButton
│   │   ├── dashboard/        # Sidebar, Header, NavLink
│   │   ├── onboarding/       # WorkspaceForm
│   │   └── ui/               # FormError
│   ├── lib/
│   │   ├── actions/          # auth.ts, onboarding.ts — Server Actions
│   │   ├── api/              # apiFetch client wrapper, billing.ts
│   │   ├── billing/          # subscription.ts — isSubscriptionActive, getStatusLabel
│   │   ├── data/             # user-context.ts — getAuthenticatedUser()
│   │   ├── supabase/         # browser + server + middleware clients
│   │   ├── types/            # database.ts — TypeScript types
│   │   └── utils/            # slug.ts
│   ├── middleware.ts         # auth session refresh + route guards
│   ├── next.config.mjs      # ✅ poweredByHeader: false, backend proxy, image domains
│   └── vercel.json          # ✅ security headers, cache headers
├── backend/               # ✅ FastAPI Python 3.11 — fundament klaar
│   ├── main.py            # FastAPI app + CORS middleware
│   ├── Dockerfile         # ✅ Productie image (gunicorn + uvicorn, non-root)
│   ├── Dockerfile.dev     # Dev image (uvicorn --reload)
│   ├── railway.toml       # ✅ Railway deployment config
│   ├── render.yaml        # ✅ Render deployment config (alternatief)
│   ├── requirements.txt   # gunicorn toegevoegd
│   ├── api/
│   │   ├── router.py      # Centrale API router (/api/v1/)
│   │   ├── health.py      # GET /api/v1/health
│   │   ├── billing.py     # POST /api/v1/billing/checkout
│   │   └── webhook.py     # POST /api/v1/billing/webhook (Stripe events)
│   ├── core/
│   │   ├── config.py      # Pydantic settings + ALLOWED_ORIGINS_EXTRA
│   │   ├── auth.py        # JWT validatie + get_current_user dependency
│   │   ├── database.py    # Supabase service-role client
│   │   └── tenant.py      # TenantContext + get_current_tenant + CurrentTenant
│   └── tests/
│       ├── test_health.py   # 4 smoke tests
│       ├── test_tenant.py   # 7 tenant middleware tests
│       ├── test_billing.py  # 5 Stripe checkout tests
│       └── test_webhook.py  # 9 Stripe webhook tests (25 totaal groen)
├── supabase/
│   ├── migrations/
│   │   └── 001_initial_schema.sql  # ✅ tenants, profiles, RLS, pgvector
│   ├── seed.sql           # ✅ Testdata voor development
│   └── README.md          # ✅ Instructies voor migraties
├── n8n-templates/         # n8n workflow exports — nog leeg
├── docs/
│   ├── deployment.md             # ✅ Vercel + Railway deploy checklist
│   └── production-readiness.md   # ✅ Go-live checklist + smoke test
├── .env.example           # ✅ Aanwezig
├── docker-compose.yml     # ✅ Aanwezig
├── PLANNING.md            # ✅ Voortgangsdocument
└── README.md              # ✅ Dit document
```

**Componenten (gepland):**
- **Frontend**: Next.js 14 App Router + Tailwind CSS — `./frontend/`
- **Backend**: FastAPI Python 3.11 REST API — `./backend/`
- **Database**: Supabase PostgreSQL + pgvector (voor vector search/RAG)
- **Auth**: Supabase Auth (JWT-gebaseerd, multi-tenant)
- **Betalingen**: Stripe Subscriptions
- **Automatisering**: n8n (self-hosted via Docker)
- **AI**: OpenAI GPT-4o + embeddings

## Installatie

```bash
git clone <repo-url>
cd "AI ONE"

# Kopieer en vul de environment variabelen in
cp .env.example .env
# Bewerk .env met jouw Supabase, Stripe en OpenAI credentials

# Frontend lokaal starten (aanbevolen tijdens development)
cd frontend
npm install
npm run dev
# → http://localhost:3000

# Of: volledige stack via Docker
docker compose up
```

> **Let op:** Backend Dockerfile wordt aangemaakt in WBS 0.2.1.

## Configuratie

| Variabele | Beschrijving | Verplicht | Voorbeeld |
|-----------|-------------|-----------|-----------|
| NEXT_PUBLIC_SUPABASE_URL | Supabase project URL | Ja | https://xxx.supabase.co |
| NEXT_PUBLIC_SUPABASE_ANON_KEY | Supabase anon key | Ja | eyJ... |
| SUPABASE_SERVICE_ROLE_KEY | Supabase service role key (backend only) | Ja | eyJ... |
| OPENAI_API_KEY | OpenAI API sleutel | Ja | sk-... |
| STRIPE_SECRET_KEY | Stripe secret key | Ja | sk_test_... |
| STRIPE_WEBHOOK_SECRET | Stripe webhook signing secret | Ja | whsec_... |
| NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY | Stripe publishable key | Ja | pk_test_... |
| JWT_SECRET | Supabase JWT secret (voor backend validatie) | Ja | Uit Supabase dashboard |
| N8N_BASIC_AUTH_USER | n8n admin gebruikersnaam | Ja | admin |
| N8N_BASIC_AUTH_PASSWORD | n8n admin wachtwoord | Ja | changeme |

## Gebruik

*Nog niet van toepassing — systeem is nog in de opbouwfase.*

## API-documentatie

### POST /api/v1/billing/webhook
**Beschrijving:** Ontvangt Stripe webhook events en werkt `tenants.stripe_status` bij.
**Authenticatie:** Stripe-Signature header (HMAC-SHA256) — geen JWT
**Ondersteunde events:**
| Event | Actie |
|-------|-------|
| `checkout.session.completed` | Sla `stripe_subscription_id` op |
| `customer.subscription.created/updated` | Sync `stripe_status` |
| `customer.subscription.deleted` | Zet `stripe_status = 'canceled'` |
| `invoice.payment_failed` | Zet `stripe_status = 'past_due'` |

**Response:**
```json
{ "data": { "received": true }, "meta": { "count": 1 } }
```
**Foutcodes:** 400 INVALID\_SIGNATURE · 400 INVALID\_PAYLOAD

**Configuratie in Stripe dashboard:**
```
Endpoint URL: https://your-domain.com/api/v1/billing/webhook
Events: checkout.session.completed, customer.subscription.*, invoice.payment_failed
```

---

### POST /api/v1/billing/checkout
**Beschrijving:** Maakt een Stripe Checkout Session aan voor een subscription.
**Authenticatie:** Bearer JWT (Supabase) — vereist actieve/trialing tenant
**Request body:**
```json
{ "price_id": "price_xxx" }
```
**Response:**
```json
{ "data": { "checkout_url": "https://checkout.stripe.com/..." }, "meta": { "count": 1 } }
```
**Foutcodes:** 400 INVALID\_PRICE\_ID · 401 · 403 SUBSCRIPTION\_INACTIVE · 503 STRIPE\_NOT\_CONFIGURED

### GET /api/v1/health
**Beschrijving:** Publieke health check — geen authenticatie vereist.
**Authenticatie:** Geen
**Response:**
```json
{
  "data": { "status": "ok", "environment": "development", "version": "0.1.0" },
  "meta": { "count": 1 }
}
```
**Foutcodes:** Geen (altijd 200 als de server draait)

## Deployment

*Deployment configuratie wordt opgezet in WBS 0.5.1 (Vercel) en 0.5.2 (backend).*

## Wat is er gebouwd

### ✅ Voltooid
- **[WBS 0.1.1]** Repository structuur & project initialisatie: directorystructuur, `.env.example`, `docker-compose.yml`, `.gitignore`.
- **[WBS 0.1.2]** Supabase schema: `tenants` tabel, `profiles` tabel, RLS policies, pgvector extensie, auto-profile trigger na signup. Zie `supabase/migrations/001_initial_schema.sql`.
- **[WBS 0.1.3]** Next.js 14 frontend: Tailwind, Supabase browser + server clients, auth middleware, TypeScript database types.
- **[WBS 0.2.1]** FastAPI backend: `main.py`, `core/config.py`, `core/auth.py` (JWT dep.), `core/database.py`, `GET /api/v1/health`, 4 pytest tests.
- **[WBS 0.2.2]** Multi-tenant middleware: `TenantContext`, `get_current_tenant`, `CurrentTenant` alias, 7 pytest tests.
- **[WBS 0.3.1]** Auth UI: `/auth/login`, `/auth/register`, `/auth/callback`, `/auth/check-email`. Server Actions + `useActionState`.
- **[WBS 0.3.2]** Onboarding: `/onboarding` server page, `WorkspaceForm`, `setupWorkspace` Server Action, slug utility.
- **[WBS 0.3.3]** Dashboard shell: `Sidebar`, `Header`, `NavLink`, `getAuthenticatedUser()`, overview pagina.
- **[WBS 0.4.1]** Stripe checkout: `POST /api/v1/billing/checkout` (customer aanmaken + sessie), `apiFetch` client wrapper, `/dashboard/upgrade` pricing pagina, `UpgradeButton`, success/cancel pages, 5 pytest tests.
- **[WBS 0.4.2]** Stripe webhook: `POST /api/v1/billing/webhook` — Stripe-Signature verificatie, 4 event types afgehandeld (`checkout.session.completed`, `subscription.updated/deleted`, `invoice.payment_failed`), customer-lookup fallback, 9 pytest tests (25 totaal groen).
- **[WBS 0.4.3]** Subscription gating: `isSubscriptionActive()` helper, `<UpgradePrompt>` component, `<SubscriptionGate>` Server Component wrapper. Sidebar badge verbeterd (linkt naar upgrade als inactief). Dashboard toont waarschuwingskaart bij ontbrekend abonnement. TypeScript 0 errors.
- **[WBS 0.5.1]** Vercel deployment: `vercel.json` (security headers, cache headers), `next.config.mjs` (`poweredByHeader: false`, backend proxy rewrite via `rewrites()`), upgrade naar **Next.js 15 + React 19**, `next build` slaagt, `docs/deployment.md` stap-voor-stap checklist.
- **[WBS 0.5.2]** Backend deployment: `Dockerfile` (productie, non-root user, gunicorn + uvicorn workers), `.dockerignore`, `railway.toml`, `render.yaml`, `ALLOWED_ORIGINS_EXTRA` env var voor Vercel preview-URLs, `docs/deployment.md` backend-sectie compleet.
- **[WBS 0.6.1]** CI pipeline: `.github/workflows/ci.yml` — frontend (tsc + `next build`) en backend (`pytest`) draaien automatisch op elke push/PR naar `main`. Node 20 + Python 3.11, dependency caching, concurrency cancel.
- **[WBS 0.6.2]** Fase 0 afsluiting: `docs/production-readiness.md` checklist met 8 secties en smoke test procedure. PLANNING.md Fase 0 gesloten. Module 0 = **100% voltooid**.

### ⏳ Volgende stap
- **Module 1 — Bedrijfsassistent** starten (na stakeholder-goedkeuring Fase 0)
- **[WBS 0.4.3]** Subscription gating: toegang op basis van stripe_status
- **[WBS 0.5.1]** Vercel deployment configuratie

## Roadmap

| Module | Naam | Status |
|--------|------|--------|
| Module 0 | SaaS Fundament (auth, multi-tenancy, billing) | ✅ Voltooid |
| Module 1 | Bedrijfsassistent (AI chat, GPT-4o SSE streaming) | ✅ Voltooid |
| Module 1A | Ollama LLM + RAG Klant-systemen (Exact, AFAS, M365, SQL) | ⏳ Gepland (~84u) |
| Module 2 | Kennisbank (vector search, RAG) | ⏳ Gepland |
| Module 3 | Procesautomatisering (n8n workflows) | ⏳ Gepland |

## Bekende beperkingen

- Docker Dockerfiles voor frontend en backend nog niet aanwezig (WBS 0.1.3 / 0.2.1)
- Supabase schema en migraties nog niet opgezet (WBS 0.1.2)
