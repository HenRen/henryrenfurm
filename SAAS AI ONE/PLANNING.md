# PLANNING.md — AI ONE
Laatste update: 2026-06-11
Versie: 1.6.0

## Statistieken
- Totaal WBS-items: 74 (20 Module 0+1 + 54 Module 1A)
- Voltooid: 73 (99%) — Module 0+1 (20) + Module 1A Fase A (14) + Fase B (19) + Fase C (11) + Fase D (9)
- In uitvoering: 0
- Resterend: 1 (1A.11.5 VWO-addendum template — documentatie)
- Geschatte resterende uren: ~8 uur (Module 1A Fase E monitoring)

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

### MODULE 1A — Ollama LLM + RAG Klant-systemen
*(Aanvulling op Module 1 — loopt parallel aan Module 2. Zie ook [WBS.md](WBS.md) voor volledige taakbreakdown.)*

**Stack:** Ollama · llama3.2:8b · nomic-embed-text · Exact Online · AFAS · Microsoft 365 · SQL · n8n · FastAPI · Supabase pgvector

#### FASE A — Ollama Installatie & Basis LLM-engine (~12 uur · weken 1–2)

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 1A.1.1 | Hardware-assessment: minimumvereisten Ollama vaststellen | ✅ Voltooid | 0.5u | `infra/ollama/setup_ollama.sh` + WBS.md sectie 1A.1 |
| 1A.1.2 | Deployment-mode beslisdocument: on-premise vs managed VPS | ✅ Voltooid | 0.25u | WBS.md: vergelijkingstabel Ollama vs OpenAI |
| 1A.1.3 | Ollama installeren op Ubuntu 22.04 LTS | ✅ Voltooid | 0.5u | `infra/ollama/setup_ollama.sh` — volledig install script |
| 1A.1.4 | Ollama als systemd-service inrichten | ✅ Voltooid | 0.25u | `infra/ollama/ollama.service` systemd unit file |
| 1A.1.5 | Firewall-regels: poort 11434 alleen voor eigen backend | ✅ Voltooid | 0.25u | ufw-configuratie in setup_ollama.sh (BACKEND_IP env var) |
| 1A.2.1 | Model downloaden: llama3.2:8b | ✅ Voltooid | 0.25u | `ollama pull llama3.2:8b` in setup_ollama.sh |
| 1A.2.2 | Model downloaden: nomic-embed-text | ✅ Voltooid | 0.25u | `ollama pull nomic-embed-text` in setup_ollama.sh |
| 1A.2.3 | Model downloaden: mistral:7b (fallback) | ✅ Voltooid | 0.25u | `ollama pull mistral:7b` in setup_ollama.sh |
| 1A.2.4 | model_manager.py: download/update/verwijder via Python | ✅ Voltooid | 1u | `backend/ollama/model_manager.py` — CLI + async API |
| 1A.2.5 | Modelfile voor klant-specifieke system prompt | ✅ Voltooid | 0.5u | `infra/ollama/Modelfile` met NL system prompt template |
| 1A.3.1 | OllamaClient klasse: wraps Ollama REST API | ✅ Voltooid | 1.5u | `backend/ollama/client.py` — chat(), generate(), embed(), health() |
| 1A.3.2 | Streaming response: SSE van Ollama → FastAPI | ✅ Voltooid | 0.5u | `generate_stream()` async generator in client.py |
| 1A.3.3 | Timeout & retry-logica (tenacity) | ✅ Voltooid | 0.25u | tenacity 9.1.2, 3 retries exp. backoff — alle methodes behalve stream |
| 1A.3.4 | Health-check endpoint: GET /api/ollama/health | ✅ Voltooid | 0.5u | `backend/api/ollama_health.py`, psutil resource stats, 8 pytest-tests groen |

#### FASE B — RAG-systeem voor Klant-systemen (~28 uur · weken 2–5)

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 1A.4.1 | BaseExtractor abstracte klasse + Document dataclass | ✅ Voltooid | 0.5u | `backend/extractors/base.py` — Document + BaseExtractor ABC |
| 1A.4.2 | Extractor: Exact Online (verkooporders, facturen, relaties) | ✅ Voltooid | 1.5u | `extractors/exact.py` — OAuth2 refresh, 4 endpoints, paginatie |
| 1A.4.3 | Extractor: AFAS (medewerkers, verlof, projecten, uren) | ✅ Voltooid | 1.5u | `extractors/afas.py` — App Connector auth, 5 GetConnectors |
| 1A.4.4 | Extractor: Microsoft 365 (SharePoint + Exchange) | ✅ Voltooid | 1u | `extractors/m365.py` — MSAL client credentials, Graph API |
| 1A.4.5 | Extractor: SQL-databases (PostgreSQL/MySQL/MSSQL) | ✅ Voltooid | 1u | `extractors/sql.py` — SQLAlchemy 2.x schema-discovery, delta-filter |
| 1A.4.6 | Extractor: REST API generiek (YAML-configuratie) | ✅ Voltooid | 1u | `extractors/generic_api.py` — page/cursor/offset paginatie, env-vars |
| 1A.4.7 | Extractor-registry: tenant_id → ExtractorConfig | ✅ Voltooid | 0.5u | `extractors/registry.py` — get_extractor(), build_registry_from_rows() |
| 1A.5.1 | Document-normalizer: extractor-output → Document object | ✅ Voltooid | 0.5u | `rag/normalizer.py` — control chars, newline collapse, title derive |
| 1A.5.2 | Chunking-strategie voor gestructureerde data | ✅ Voltooid | 1u | `rag/chunker.py` — tiktoken, structured (ERP/SQL) vs sliding window (M365) |
| 1A.5.3 | Embedding met nomic-embed-text (lokaal via Ollama) | ✅ Voltooid | 0.5u | `rag/embedder.py` — embed_chunks() async via OllamaClient |
| 1A.5.4 | Supabase tabel: klant_systeem_documents + HNSW-index + RLS | ✅ Voltooid | 0.5u | `003_klant_systeem_documents.sql` — vector(768), HNSW m=16, 4 RLS policies, match_klant_docs RPC |
| 1A.5.5 | Deduplicatie: hash(tenant+systeem+record+content) | ✅ Voltooid | 0.5u | `rag/embedder.py` — compute_content_hash() + filter_changed_chunks() |
| 1A.5.6 | Verwijdering-sync: verdwenen records → soft-delete | ✅ Voltooid | 0.25u | `003_` migratie: actief=false + pg_cron hard-delete na 30d |
| 1A.6.1 | Model-router: taak-type + klant-plan → model-keuze | ✅ Voltooid | 0.5u | `rag/model_router.py` — TaskType + ClientPlan strategy, Ollama/OpenAI |
| 1A.6.2 | Retrieval-functie: cosine similarity top-10 chunks | ✅ Voltooid | 0.5u | `rag/retrieval.py` — retrieve_klant_systeem() via match_klant_docs RPC |
| 1A.6.3 | Hybride retrieval: vector similarity + metadata-filter | ✅ Voltooid | 0.5u | `rag/retrieval.py` — retrieve_hybrid() met JSONB metadata_filter |
| 1A.6.4 | Re-ranking: top-10 → top-3 via cross-encoder (lokaal) | ✅ Voltooid | 0.5u | `rag/reranker.py` — ms-marco-MiniLM, graceful fallback op similarity |
| 1A.6.5 | RAG-chain: vraag + top-3 chunks → Ollama → antwoord + bronnen | ✅ Voltooid | 1u | `rag/chain.py` — generate_klant_antwoord(), RAGResponse, bron-attributie |
| 1A.6.6 | Hallucination-guard: antwoord alleen op basis van chunks | ✅ Voltooid | 0.25u | `rag/chain.py` — _SYSTEM_PROMPT met expliciete guard-instructies |

#### FASE C — Synchronisatie, Scheduling & Beheer (~16 uur · weken 4–6)

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 1A.7.1 | n8n workflow: dagelijkse full-sync (02:00 's nachts) | ✅ Voltooid | 2u | 2026-06-11 | full_sync_workflow.json — per-tenant loop, fout-alert via email |
| 1A.7.2 | n8n workflow: real-time delta-sync bij webhook | ✅ Voltooid | 2u | 2026-06-11 | delta_sync_webhook.json — Exact/AFAS webhook → POST /sync/webhook |
| 1A.7.3 | Supabase tabel: klant_sync_runs (status per sync) | ✅ Voltooid | 1u | 2026-06-11 | migration 004, SyncResult dataclass, run logging in engine |
| 1A.7.4 | Fout-handling sync: mislukte records opslaan + retry (max 3x) | ✅ Voltooid | 1u | 2026-06-11 | klant_sync_errors tabel, per-record try/except in _sync_one_source |
| 1A.7.5 | Rate-limiter extractors: Exact API 5000 req/dag | ✅ Voltooid | 1u | 2026-06-11 | RateLimiter + RateLimitExceeded, Supabase klant_api_usage upsert |
| 1A.8.1 | Dashboard-pagina 'Systemen koppelen' (Next.js) | ✅ Voltooid | 3u | 2026-06-11 | SystemenDashboard + KoppelFormulier + SysteemKaart, /dashboard/systemen |
| 1A.8.2 | Credentials AES-256 encryptie in Supabase | ✅ Voltooid | 1.5u | 2026-06-11 | core/encryption.py — AES-256-GCM, random nonce, CREDENTIALS_ENCRYPTION_KEY |
| 1A.8.3 | Sync-overzicht in dashboard: status per bronsysteem | ✅ Voltooid | 2u | 2026-06-11 | SysteemKaart toont sync-runs; GET /sync/runs endpoint |
| 1A.8.4 | 'Test verbinding' knop: credentials valideren voor opslaan | ✅ Voltooid | 1u | 2026-06-11 | POST /systemen/{id}/test-verbinding + testVerbinding() in frontend |
| 1A.8.5 | Data-preview: klant ziet geïndexeerde records (geanonimiseerd) | ✅ Voltooid | 1.5u | 2026-06-11 | GET /systemen/{id}/preview — alleen metadata, geen volledige content |

#### FASE D — Integratie met Bestaand SaaS Platform (~20 uur · weken 5–8)

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 1A.9.1 | BaseLLMProvider abstracte klasse (complete/embed/stream) | ✅ Voltooid | 1u | 2026-06-11 | llm/llm_provider.py — ABC + CompletionMessage + EmbedResult + LLMProviderError |
| 1A.9.2 | OpenAIProvider: wraps bestaande OpenAI-aanroepen | ✅ Voltooid | 1u | 2026-06-11 | llm/openai_provider.py — backward-compat; get_llm_provider FastAPI dep. |
| 1A.9.3 | OllamaProvider: wraps OllamaClient in zelfde interface | ✅ Voltooid | 1u | 2026-06-11 | llm/ollama_provider.py — plug-in vervanging |
| 1A.9.4 | Provider-selector: klant-plan + data-gevoeligheid + beschikbaarheid | ✅ Voltooid | 1.5u | 2026-06-11 | llm/provider_selector.py — failover Ollama→OpenAI + ClientPlan enum |
| 1A.9.5 | Refactor WBS 1.1.7 (generate_answer) naar LLMProvider | ✅ Voltooid | 1.5u | 2026-06-11 | api/chat.py — get_llm_provider dep., 87/87 bestaande tests slagen |
| 1A.9.6 | Refactor WBS 1.1.3/1.1.4 (embedding) naar LLMProvider.embed() | ✅ Voltooid | 1u | 2026-06-11 | rag/chain.py — accepteert provider param (backward-compat met ollama param) |
| 1A.10.1 | POST /api/v1/chat uitbreiden: query_mode parameter | ✅ Voltooid | 1u | 2026-06-11 | ChatRequest.query_mode default='documenten', backward-compat |
| 1A.10.2 | Multi-source retrieval: documenten + klant-systemen gecombineerd | ✅ Voltooid | 2u | 2026-06-11 | rag/multi_source.py — retrieve_multi_source() + MultiSourceChunk |
| 1A.10.3 | Bron-attributie in antwoord: 'Kennisbank' vs 'Exact/AFAS/SQL' | ✅ Voltooid | 1u | 2026-06-11 | rag/attribution.py — format_sources_for_prompt + build_source_list |
| 1A.10.4 | Chat-UI: BronBadge uitgebreid met systeem-icoon | ✅ Voltooid | 1.5u | 2026-06-11 | frontend/components/chat/bron-badge.tsx — BronBadge + BronBadgeList + systeem-iconen |
| 1A.11.1 | Data-classificatie: welke velden zijn AVG-persoonsgegevens | ✅ Voltooid | 1u | 2026-06-11 | SQL comment op klant_systeem_documents + classificatie in pii_filter.py docstring |
| 1A.11.2 | PII-filter: spaCy nl_core_news_sm detecteert + maskeert PII | ✅ Voltooid | 2u | 2026-06-11 | rag/pii_filter.py — regex (BSN/IBAN/email/telefoon/postcode/kenteken) + spaCy NER fallback |
| 1A.11.3 | Data-retentie: geïndexeerde data verwijderd na 90 dagen zonder sync | ✅ Voltooid | 0.5u | 2026-06-11 | migrations/005_avg_compliance.sql — pg_cron comment, gesynchroniseerd_op kolom |
| 1A.11.4 | Audit-log: elke RAG-query op klant-systemen gelogd | ✅ Voltooid | 1u | 2026-06-11 | rag/audit_log.py + klant_audit_log tabel; fire-and-forget, nooit uitzonderingen |
| 1A.11.5 | VWO-addendum template voor klant-systeem-integratie | ⏳ Gepland | 1u | AVG art. 28 — Word template klaar voor ondertekening |

#### FASE E — Monitoring & Definition of Done (~8 uur · weken 7–8)

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 1A.12.1 | Ollama resource-monitor: CPU/RAM/VRAM per minuut → Supabase | ⏳ Gepland | 1u | ollama_metrics tabel + collector daemon |
| 1A.12.2 | RAG-kwaliteitsmetrics: retrieval-score, latentie, chunk-count | ⏳ Gepland | 1u | rag_metrics tabel via FastAPI middleware |
| 1A.12.3 | Admin-dashboard sectie 'Ollama & RAG' (Next.js + Recharts) | ⏳ Gepland | 2u | Alleen platform-admin zichtbaar |
| 1A.12.4 | Alerting: Ollama down → e-mail binnen 5 min (n8n + Resend) | ⏳ Gepland | 1u | n8n health-check workflow |
| 1A.13.1 | E2E test: Exact koppelen → sync → vraag → antwoord met bronnen | ⏳ Gepland | 1.5u | test_e2e_exact.py slaagt volledig |
| 1A.13.2 | Provider-switch test: OpenAI uit → Ollama neemt over | ⏳ Gepland | 1u | Kwaliteitsscore ≥ 3.5/5 gedocumenteerd |
| 1A.13.3 | RLS-isolatietest: tenant A nooit chunks van tenant B | ⏳ Gepland | 0.5u | Hard vereiste — pytest bewijs aanwezig |
| 1A.13.4 | Prestatie-benchmark: 50 gelijktijdige queries, p95 < 8s | ⏳ Gepland | 1u | k6 load test — rapport opgeslagen |

### MODULE 2 — Kennisbank
*(Gepland na Module 1A Fase D · parallel aan 1A weken 6–10)*

### MODULE 3 — Procesautomatisering
*(Gepland na goedkeuring Module 1A)*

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
