# AI ONE — Deployment Gids

## Overzicht

| Component | Platform | Instructies |
|-----------|----------|-------------|
| Frontend (Next.js) | Vercel | Dit document |
| Backend (FastAPI) | Railway / Render | Stap 2 in dit document |
| Database + Auth | Supabase Cloud | Altijd actief als Supabase project aangemaakt is |
| Betalingen | Stripe | Webhook configureren na frontend deploy |

---

## Stap 1 — Supabase project aanmaken

1. Ga naar [supabase.com](https://supabase.com) → nieuw project aanmaken.
2. Voer de migratie uit:
   ```bash
   # Vanuit de repo root
   npx supabase db push --db-url "postgresql://postgres:<password>@<host>:5432/postgres"
   # Of: plak de inhoud van supabase/migrations/001_initial_schema.sql in de SQL Editor
   ```
3. Noteer de volgende waarden uit **Project Settings → API**:
   - `Project URL` → `NEXT_PUBLIC_SUPABASE_URL`
   - `anon public` key → `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - `service_role` key → `SUPABASE_SERVICE_ROLE_KEY`
4. Noteer de JWT secret uit **Project Settings → API → JWT Settings**:
   - `JWT Secret` → `JWT_SECRET` (voor de backend)
5. Voeg de Vercel productie-URL toe als **Redirect URL** in
   **Authentication → URL Configuration**:
   ```
   https://jouw-project.vercel.app/auth/callback
   ```

---

## Stap 2 — Backend deployen

De FastAPI backend heeft een productie-`Dockerfile` en configuratiebestanden voor
zowel **Railway** als **Render**. Kies één platform.

### Optie A — Railway (aanbevolen)

Railway detecteert `backend/railway.toml` en bouwt de container automatisch.

1. Ga naar [railway.app](https://railway.app) → **New Project → Deploy from GitHub repo**.
2. Selecteer de repository, stel de **Root Directory** in op `backend`.
3. Railway detecteert `railway.toml` en de `Dockerfile` automatisch.
4. Voeg de environment variabelen toe (zie tabel hieronder).
5. Na de eerste deploy: kopieer de gegenereerde URL (bijv. `https://ai-one-backend.up.railway.app`).

### Optie B — Render

1. Ga naar [render.com](https://render.com) → **New → Web Service**.
2. Koppel de GitHub repo, stel **Root Directory** in op `backend`.
3. Render leest `render.yaml` automatisch.
4. Voeg de environment variabelen toe (zie tabel hieronder).

### Environment variabelen backend

Stel de volgende variabelen in het platform dashboard in.
**Nooit** in `render.yaml` of `railway.toml` — die bestanden zitten in Git.

| Variabele | Waarde | Opmerking |
|-----------|--------|-----------|
| `SUPABASE_URL` | `https://xxxx.supabase.co` | Uit Supabase project settings |
| `SUPABASE_SERVICE_ROLE_KEY` | `eyJ...` | Uit Supabase project settings → service_role |
| `JWT_SECRET` | `...` | Uit Supabase → Settings → API → JWT Secret |
| `ENVIRONMENT` | `production` | Schakelt Swagger UI uit, activeert productie-CORS |
| `NEXT_PUBLIC_APP_URL` | `https://jouw-project.vercel.app` | Bepaalt welke origin CORS toestaat |
| `ALLOWED_ORIGINS_EXTRA` | *(leeg of extra URLs)* | Kommagescheiden extra CORS origins (bijv. preview-URLs) |
| `STRIPE_SECRET_KEY` | `sk_live_...` | Stripe dashboard → Developers → API keys |
| `STRIPE_WEBHOOK_SECRET` | `whsec_...` | Stripe dashboard → Webhooks → Signing secret |
| `STRIPE_PRICE_ID_STARTER` | `price_...` | Stripe dashboard → Products |
| `STRIPE_PRICE_ID_PRO` | `price_...` | Stripe dashboard → Products |
| `OPENAI_API_KEY` | `sk-...` | OpenAI platform |
| `WEB_CONCURRENCY` | `2` | Aantal Gunicorn workers (2× vCPU-aantal aanbevolen) |

### Lokaal testen van de productie container

```bash
cd backend
docker build -t ai-one-backend .
docker run --rm \
  -e SUPABASE_URL=https://placeholder.supabase.co \
  -e SUPABASE_SERVICE_ROLE_KEY=placeholder \
  -e JWT_SECRET=placeholder \
  -e ENVIRONMENT=production \
  -e NEXT_PUBLIC_APP_URL=http://localhost:3000 \
  -p 8000:8000 \
  ai-one-backend

# Controleer de health check
curl http://localhost:8000/api/v1/health
```

---

## Stap 3 — Vercel project aanmaken

### Via Vercel CLI

```bash
cd frontend
npm i -g vercel
vercel login
vercel link          # koppel aan of maak een Vercel project
vercel env add ...   # zie environment variabelen hieronder
vercel --prod        # eerste productie-deploy
```

### Via Vercel Dashboard

1. Ga naar [vercel.com/new](https://vercel.com/new).
2. Importeer je GitHub/GitLab/Bitbucket repository.
3. **Framework Preset**: Next.js (automatisch gedetecteerd).
4. **Root Directory**: `frontend` (stel dit in als de repo root niet de frontend is).
5. Voeg alle environment variabelen toe (zie tabel hieronder).
6. Klik **Deploy**.

---

## Environment variabelen in Vercel

Stel deze in via **Project Settings → Environment Variables**.
Markeer alle variabelen als actief voor **Production**, **Preview** en **Development** (of alleen Production als je ze per omgeving wil scheiden).

### Verplicht — Supabase

| Variabele | Waarde | Scope |
|-----------|--------|-------|
| `NEXT_PUBLIC_SUPABASE_URL` | `https://xxxx.supabase.co` | Public |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | `eyJ...` | Public |

### Verplicht — Stripe (frontend)

| Variabele | Waarde | Scope |
|-----------|--------|-------|
| `NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY` | `pk_live_...` | Public |
| `NEXT_PUBLIC_STRIPE_PRICE_ID_STARTER` | `price_...` | Public |
| `NEXT_PUBLIC_STRIPE_PRICE_ID_PRO` | `price_...` | Public |

### Verplicht — Backend verbinding

| Variabele | Waarde | Scope |
|-----------|--------|-------|
| `NEXT_PUBLIC_BACKEND_URL` | `https://jouw-backend.railway.app` | Public |
| `NEXT_PUBLIC_APP_URL` | `https://jouw-project.vercel.app` | Public |

> **Let op:** Vercel Preview Deployments krijgen automatisch een unieke URL.
> Overweeg `NEXT_PUBLIC_APP_URL` leeg te laten voor previews — de app gebruikt
> `window.location.origin` als fallback in clientcomponenten.

---

## Stap 4 — Stripe webhook configureren

Na de frontend-deploy moet Stripe weten waar het webhooks naartoe stuurt.

1. Ga naar [Stripe Dashboard → Developers → Webhooks](https://dashboard.stripe.com/webhooks).
2. Klik **Add endpoint**.
3. **Endpoint URL**:
   ```
   https://jouw-backend.railway.app/api/v1/billing/webhook
   ```
   *(De webhook draait op de **backend**, niet op Vercel.)*
4. **Events to send** — selecteer:
   - `checkout.session.completed`
   - `customer.subscription.created`
   - `customer.subscription.updated`
   - `customer.subscription.deleted`
   - `invoice.payment_failed`
5. Na aanmaken: kopieer de **Signing secret** (`whsec_...`) en stel hem in als
   `STRIPE_WEBHOOK_SECRET` in de **backend** omgeving.

---

## Stap 5 — Supabase Auth redirect URLs bijwerken

Voor elke Vercel Preview URL én de productie-URL:

1. Ga naar **Supabase → Authentication → URL Configuration**.
2. Voeg toe onder **Redirect URLs**:
   ```
   https://jouw-project.vercel.app/auth/callback
   https://*.vercel.app/auth/callback
   ```
   De tweede patroon dekt alle Preview Deployments automatisch.

---

## Stap 6 — Smoke test na deploy

```bash
# Frontend bereikbaar
curl -I https://jouw-project.vercel.app

# Backend health via proxy
curl https://jouw-project.vercel.app/api/backend/health

# Auth flow
# 1. Ga naar https://jouw-project.vercel.app/auth/register
# 2. Registreer een account
# 3. Bevestig de e-mail
# 4. Doorloop onboarding
# 5. Dashboard zichtbaar? → deploy geslaagd
```

---

## Automatische deploys

Vercel deployt automatisch wanneer je naar de gekoppelde Git-branch pusht:

| Branch | Omgeving |
|--------|----------|
| `main` | Production |
| Elke andere branch | Preview |

Zorg dat de GitHub Actions / CI pipeline `tsc --noEmit` en `next build` draait
vóór de merge, zodat een gebroken build nooit in productie terechtkomt.

---

## Bekende beperkingen

- **Edge Runtime**: de app gebruikt `@supabase/ssr` met cookies — volledig
  compatibel met de Node.js runtime op Vercel. Edge Runtime wordt **niet**
  gebruikt.
- **ISR / Static**: alle dashboard-pagina's zijn dynamisch (server-rendered)
  omdat ze afhankelijk zijn van de Supabase-sessie. Landing pages kunnen in de
  toekomst statisch gemaakt worden.
