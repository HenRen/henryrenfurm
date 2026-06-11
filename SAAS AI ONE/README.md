# AI ONE
> Multi-tenant SaaS platform met AI bedrijfsassistent, kennisbank en procesautomatisering.

**Status:** 🚧 In ontwikkeling | Fase 0/4 | 20% voltooid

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
│   ├── app/               # App Router (layout, globals.css, homepage)
│   ├── lib/
│   │   ├── supabase/      # browser + server + middleware clients
│   │   └── types/         # database.ts — TypeScript types voor schema
│   └── middleware.ts      # auth session refresh + route guards
├── backend/               # FastAPI Python 3.11 — nog niet gebouwd
├── supabase/
│   ├── migrations/
│   │   └── 001_initial_schema.sql  # ✅ tenants, profiles, RLS, pgvector
│   ├── seed.sql           # ✅ Testdata voor development
│   └── README.md          # ✅ Instructies voor migraties
├── n8n-templates/         # n8n workflow exports — nog leeg
├── docs/                  # Aanvullende documentatie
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

*Nog geen endpoints beschikbaar — backend wordt gebouwd in WBS 0.2.1.*

## Deployment

*Deployment configuratie wordt opgezet in WBS 0.5.1 (Vercel) en 0.5.2 (backend).*

## Wat is er gebouwd

### ✅ Voltooid
- **[WBS 0.1.1]** Repository structuur & project initialisatie: directorystructuur, `.env.example`, `docker-compose.yml`, `.gitignore`.
- **[WBS 0.1.2]** Supabase schema: `tenants` tabel, `profiles` tabel, RLS policies, pgvector extensie, auto-profile trigger na signup. Zie `supabase/migrations/001_initial_schema.sql`.
- **[WBS 0.1.3]** Next.js 14 frontend: `package.json`, `tsconfig.json`, Tailwind design tokens, Supabase browser + server clients, auth middleware (sessie refresh + route guards), TypeScript database types, `Dockerfile.dev`.

### ⏳ Volgende 3 items
- **[WBS 0.2.1]** FastAPI project initialiseren + auth middleware + health endpoint
- **[WBS 0.2.2]** Multi-tenant middleware: tenant_id extractie uit JWT
- **[WBS 0.3.1]** Supabase Auth integratie (login/register pagina's)

## Roadmap

| Module | Naam | Status |
|--------|------|--------|
| Module 0 | SaaS Fundament (auth, multi-tenancy, billing) | 🔄 In uitvoering |
| Module 1 | Bedrijfsassistent (AI chat, document Q&A) | ⏳ Gepland |
| Module 2 | Kennisbank (vector search, RAG) | ⏳ Gepland |
| Module 3 | Procesautomatisering (n8n workflows) | ⏳ Gepland |

## Bekende beperkingen

- Docker Dockerfiles voor frontend en backend nog niet aanwezig (WBS 0.1.3 / 0.2.1)
- Supabase schema en migraties nog niet opgezet (WBS 0.1.2)
