# Supabase — AI ONE

## Migraties toepassen

### Optie A — Supabase SQL Editor (aanbevolen voor eerste setup)
1. Ga naar je Supabase project dashboard
2. Open **SQL Editor**
3. Kopieer de inhoud van `migrations/001_initial_schema.sql`
4. Klik **Run**

### Optie B — Supabase CLI
```bash
# Installeer Supabase CLI
brew install supabase/tap/supabase

# Link je project (gebruik je project ref uit dashboard URL)
supabase link --project-ref jouw-project-ref

# Push migraties
supabase db push
```

## Seed data (development)
```sql
-- Voer uit in SQL Editor NA de migratie
-- Zie supabase/seed.sql
```

## RLS verificatie
Na het aanmaken van twee testgebruikers via het Supabase Auth dashboard:
1. Log in als gebruiker A → `select * from tenants` mag alleen tenant A tonen
2. Log in als gebruiker B → `select * from tenants` mag alleen tenant B tonen

## Tabellen

| Tabel | Beschrijving |
|-------|-------------|
| `tenants` | Eén rij per betalende klant/organisatie |
| `profiles` | Uitbreiding van `auth.users` met tenant-lidmaatschap en rol |

## Extensies
- `uuid-ossp` — UUID generatie
- `vector` (pgvector) — Vector embeddings voor RAG (Module 2)
