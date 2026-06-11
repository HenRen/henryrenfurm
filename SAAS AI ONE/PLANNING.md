# PLANNING.md — AI ONE
Laatste update: 2026-06-11
Versie: 2.0.0

## Statistieken
- Totaal WBS-items: 141 (74 bestaand + 67 nieuw Module 2, 3 en 4)
- Voltooid: 116 (82%) — Module 0+1 (20) + Module 1A Fase A (14) + Fase B (19) + Fase C (10) + Fase D (14) + Fase E (7) + Module 2 (16) + Module 3 (16)
- In uitvoering: 0
- Resterend: 25 (1A.11.5 + 1A.13.1 + 1A.13.4 + Module 4×23 - 1 benchmark)
- Geschatte resterende uren: ~184 uur

### Uitsplitsing resterend per module
| Module | Items resterend | Uren |
|--------|----------------|------|
| Module 1A Fase E (monitoring) | 2 | ~2 uur |
| Module 2 — Kennisbank | 0 | ✅ Voltooid |
| Module 3 — Procesautomatisering | 0 | ✅ Voltooid |
| Module 4 — AI Functioneel Beheer-as-a-Service | 36 | ~90 uur |
| **Totaal** | **77** | **~158 uur** |

---

## Productportfolio

| Prioriteit | Module | Product | Status | Waarom |
|-----------|--------|---------|--------|--------|
| 1 | Module 1 + 1A | AI Bedrijfsassistent + Ollama RAG | 🔄 55% voltooid | Snel te bouwen, breed inzetbaar, basis voor alles |
| 2 | Module 3 | AI Procesautomatisering Platform | ⏳ Gepland | Grootste ROI voor klanten |
| 3 | Module 4 | AI Functioneel Beheer-as-a-Service | ⏳ Gepland | Sluit direct aan op fintech/FA-ervaring eigenaar |
| 4 | Module 2 | AI Kennisbank Zoeksysteem | ⏳ Gepland | Aanvullend op Module 1, hoge hergebruik van RAG-code |

---

## Huidige fase
Module 1A Fase E — Monitoring & Definition of Done
Status: 🔄 IN UITVOERING
Gestart: 2026-06-11

---

## WBS Voortgang

### MODULE 0 — SaaS Fundament ✅ VOLLEDIG VOLTOOID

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
| 0.4.3 | Subscription gating: toegang op basis van stripe_status | ✅ Voltooid | 0.5u | 2026-06-11 | isSubscriptionActive(), UpgradePrompt, SubscriptionGate (Server Component), sidebar badge, dashboard statuskaart |
| 0.5.1 | Vercel configuratie frontend | ✅ Voltooid | 1u | 2026-06-11 | vercel.json (security headers), next.config.mjs, React 19 + Next.js 15 upgrade, next build ✓ |
| 0.5.2 | Railway/Render configuratie backend | ✅ Voltooid | 0.5u | 2026-06-11 | Dockerfile (productie, non-root, gunicorn), .dockerignore, railway.toml, render.yaml |
| 0.6.1 | GitHub Actions CI pipeline | ✅ Voltooid | 0.25u | 2026-06-11 | .github/workflows/ci.yml: frontend (tsc + next build) + backend (pytest) |
| 0.6.2 | Fase 0 afsluiting + production readiness | ✅ Voltooid | 0.25u | 2026-06-11 | docs/production-readiness.md, PLANNING.md gesloten |

---

### MODULE 1 — AI Bedrijfsassistent ✅ BASIS VOLTOOID

| WBS-code | Taak | Status | Uren besteed | Datum voltooid | Opmerkingen |
|----------|------|--------|--------------|----------------|-------------|
| 1.1.1 | DB schema: conversations + messages tabellen + RLS | ✅ Voltooid | 0.5u | 2026-06-12 | 002_chat_schema.sql: conversations, messages, 4+3 RLS policies |
| 1.2.1 | Backend: POST /api/v1/chat/completions (GPT-4o, SSE streaming) | ✅ Voltooid | 1u | 2026-06-12 | AsyncOpenAI streaming, conversation aanmaken, messages persisteren, 5 tests |
| 1.2.2 | Backend: conversation CRUD (list / get / delete) | ✅ Voltooid | 0.5u | 2026-06-12 | GET list + GET detail + DELETE, 6 pytest-tests, 36 totaal groen |
| 1.3.1 | Frontend: chat UI (streaming weergave, invoerveld, SubscriptionGate) | ✅ Voltooid | 1u | 2026-06-12 | ChatInterface, MessageBubble, ChatInput, /dashboard/assistent |
| 1.3.2 | Frontend: gesprekken sidebar (lijst, nieuw gesprek, verwijderen) | ✅ Voltooid | 0.5u | 2026-06-12 | ConversationSidebar, URL-state navigatie, optimistic delete |

---

### MODULE 1A — Ollama LLM + RAG Klant-systemen 🔄 IN UITVOERING (55% voltooid)

*(Aanvulling op Module 1 — loopt parallel. Stack: Ollama · llama3.2:8b · nomic-embed-text · Exact · AFAS · M365 · SQL · n8n)*

#### FASE A ✅ VOLLEDIG VOLTOOID (~12 uur)

| WBS-code | Taak | Status | Uren | Datum | Opmerkingen |
|----------|------|--------|------|-------|-------------|
| 1A.1.1 | Hardware-assessment: minimumvereisten Ollama | ✅ Voltooid | 0.5u | 2026-06-11 | infra/ollama/setup_ollama.sh + WBS.md |
| 1A.1.2 | Deployment-mode beslisdocument | ✅ Voltooid | 0.25u | 2026-06-11 | Vergelijkingstabel WBS.md |
| 1A.1.3 | Ollama installeren op Ubuntu 22.04 LTS | ✅ Voltooid | 0.5u | 2026-06-11 | infra/ollama/setup_ollama.sh |
| 1A.1.4 | Ollama als systemd-service | ✅ Voltooid | 0.25u | 2026-06-11 | infra/ollama/ollama.service |
| 1A.1.5 | Firewall-regels: poort 11434 alleen voor backend | ✅ Voltooid | 0.25u | 2026-06-11 | ufw-configuratie in setup_ollama.sh |
| 1A.2.1 | Model: llama3.2:8b | ✅ Voltooid | 0.25u | 2026-06-11 | ollama pull in setup script |
| 1A.2.2 | Model: nomic-embed-text | ✅ Voltooid | 0.25u | 2026-06-11 | ollama pull in setup script |
| 1A.2.3 | Model: mistral:7b (fallback) | ✅ Voltooid | 0.25u | 2026-06-11 | ollama pull in setup script |
| 1A.2.4 | model_manager.py | ✅ Voltooid | 1u | 2026-06-11 | backend/ollama/model_manager.py |
| 1A.2.5 | Modelfile voor klant-specifieke system prompt | ✅ Voltooid | 0.5u | 2026-06-11 | infra/ollama/Modelfile |
| 1A.3.1 | OllamaClient klasse | ✅ Voltooid | 1.5u | 2026-06-11 | backend/ollama/client.py |
| 1A.3.2 | Streaming response SSE | ✅ Voltooid | 0.5u | 2026-06-11 | generate_stream() async generator |
| 1A.3.3 | Timeout & retry-logica (tenacity) | ✅ Voltooid | 0.25u | 2026-06-11 | 3 retries exp. backoff |
| 1A.3.4 | Health-check endpoint | ✅ Voltooid | 0.5u | 2026-06-11 | backend/api/ollama_health.py, 8 tests |

#### FASE B ✅ VOLLEDIG VOLTOOID (~28 uur)

| WBS-code | Taak | Status | Uren | Datum | Opmerkingen |
|----------|------|--------|------|-------|-------------|
| 1A.4.1 | BaseExtractor + Document dataclass | ✅ Voltooid | 0.5u | 2026-06-11 | backend/extractors/base.py — Document + BaseExtractor ABC |
| 1A.4.2 | Extractor: Exact Online | ✅ Voltooid | 1.5u | 2026-06-11 | extractors/exact.py — OAuth2 refresh, 4 endpoints, paginatie |
| 1A.4.3 | Extractor: AFAS | ✅ Voltooid | 1.5u | 2026-06-11 | extractors/afas.py — App Connector auth, 5 GetConnectors |
| 1A.4.4 | Extractor: Microsoft 365 | ✅ Voltooid | 1u | 2026-06-11 | extractors/m365.py — MSAL client credentials, Graph API |
| 1A.4.5 | Extractor: SQL-databases | ✅ Voltooid | 1u | 2026-06-11 | extractors/sql.py — SQLAlchemy 2.x schema-discovery |
| 1A.4.6 | Extractor: REST API generiek (YAML) | ✅ Voltooid | 1u | 2026-06-11 | extractors/generic_api.py |
| 1A.4.7 | Extractor-registry | ✅ Voltooid | 0.5u | 2026-06-11 | extractors/registry.py |
| 1A.5.1 | Document-normalizer | ✅ Voltooid | 0.5u | 2026-06-11 | rag/normalizer.py |
| 1A.5.2 | Chunking gestructureerde data | ✅ Voltooid | 1u | 2026-06-11 | rag/chunker.py — tiktoken, structured vs sliding window |
| 1A.5.3 | Embedding nomic-embed-text (Ollama) | ✅ Voltooid | 0.5u | 2026-06-11 | rag/embedder.py |
| 1A.5.4 | Supabase tabel klant_systeem_documents + HNSW + RLS | ✅ Voltooid | 0.5u | 2026-06-11 | 003_klant_systeem_documents.sql |
| 1A.5.5 | Deduplicatie via content hash | ✅ Voltooid | 0.5u | 2026-06-11 | rag/embedder.py — SHA-256 hash |
| 1A.5.6 | Verwijdering-sync: soft-delete | ✅ Voltooid | 0.25u | 2026-06-11 | pg_cron hard-delete na 30d |
| 1A.6.1 | Model-router | ✅ Voltooid | 0.5u | 2026-06-11 | rag/model_router.py — TaskType + ClientPlan strategy |
| 1A.6.2 | Retrieval cosine similarity top-10 | ✅ Voltooid | 0.5u | 2026-06-11 | rag/retrieval.py — retrieve_klant_systeem() |
| 1A.6.3 | Hybride retrieval + metadata-filter | ✅ Voltooid | 0.5u | 2026-06-11 | rag/retrieval.py — retrieve_hybrid() JSONB filter |
| 1A.6.4 | Re-ranking cross-encoder | ✅ Voltooid | 0.5u | 2026-06-11 | rag/reranker.py — ms-marco-MiniLM, fallback similarity |
| 1A.6.5 | RAG-chain Ollama + bronnen | ✅ Voltooid | 1u | 2026-06-11 | rag/chain.py — generate_klant_antwoord(), RAGResponse |
| 1A.6.6 | Hallucination-guard | ✅ Voltooid | 0.25u | 2026-06-11 | rag/chain.py — NL systeem-prompt met expliciete guard |

#### FASE C ✅ VOLLEDIG VOLTOOID (~16 uur)

| WBS-code | Taak | Status | Uren | Datum | Opmerkingen |
|----------|------|--------|------|-------|-------------|
| 1A.7.1 | n8n workflow: dagelijkse full-sync (02:00) | ✅ Voltooid | 2u | 2026-06-11 | full_sync_workflow.json — per-tenant loop, fout-alert email |
| 1A.7.2 | n8n workflow: real-time delta-sync bij webhook | ✅ Voltooid | 2u | 2026-06-11 | delta_sync_webhook.json — Exact/AFAS webhook → POST /sync/webhook |
| 1A.7.3 | Supabase tabel klant_sync_runs | ✅ Voltooid | 1u | 2026-06-11 | migration 004, SyncResult dataclass, run logging in engine |
| 1A.7.4 | Fout-handling sync: mislukte records + retry max 3x | ✅ Voltooid | 1u | 2026-06-11 | klant_sync_errors tabel, per-record try/except |
| 1A.7.5 | Rate-limiter extractors: Exact API 4500 req/dag | ✅ Voltooid | 1u | 2026-06-11 | RateLimiter + RateLimitExceeded, klant_api_usage upsert |
| 1A.8.1 | Dashboard 'Systemen koppelen' (Next.js) | ✅ Voltooid | 3u | 2026-06-11 | SystemenDashboard + KoppelFormulier + SysteemKaart |
| 1A.8.2 | Credentials AES-256-GCM encryptie in Supabase | ✅ Voltooid | 1.5u | 2026-06-11 | core/encryption.py — random nonce, CREDENTIALS_ENCRYPTION_KEY |
| 1A.8.3 | Sync-overzicht in dashboard | ✅ Voltooid | 2u | 2026-06-11 | SysteemKaart toont sync-runs; GET /sync/runs endpoint |
| 1A.8.4 | 'Test verbinding' knop | ✅ Voltooid | 1u | 2026-06-11 | POST /systemen/{id}/test-verbinding + frontend |
| 1A.8.5 | Data-preview (geanonimiseerd) | ✅ Voltooid | 1.5u | 2026-06-11 | GET /systemen/{id}/preview — alleen metadata |

#### FASE D ✅ VOLLEDIG VOLTOOID (~20 uur)

| WBS-code | Taak | Status | Uren | Datum | Opmerkingen |
|----------|------|--------|------|-------|-------------|
| 1A.9.1 | BaseLLMProvider abstracte klasse (complete/embed/stream) | ✅ Voltooid | 1u | 2026-06-11 | llm/llm_provider.py — ABC + CompletionMessage + EmbedResult + LLMProviderError |
| 1A.9.2 | OpenAIProvider: wraps bestaande OpenAI-aanroepen | ✅ Voltooid | 1u | 2026-06-11 | llm/openai_provider.py — backward-compat; get_llm_provider FastAPI dep. |
| 1A.9.3 | OllamaProvider: wraps OllamaClient in dezelfde interface | ✅ Voltooid | 1u | 2026-06-11 | llm/ollama_provider.py — plug-in vervanging |
| 1A.9.4 | Provider-selector: klant-plan + data-gevoeligheid + beschikbaarheid | ✅ Voltooid | 1.5u | 2026-06-11 | llm/provider_selector.py — failover Ollama→OpenAI + ClientPlan enum |
| 1A.9.5 | Refactor WBS 1.1.7 (generate_answer) naar LLMProvider | ✅ Voltooid | 1.5u | 2026-06-11 | api/chat.py — get_llm_provider dep., 87/87 bestaande tests slagen |
| 1A.9.6 | Refactor WBS 1.1.3/1.1.4 (embedding) naar LLMProvider.embed() | ✅ Voltooid | 1u | 2026-06-11 | rag/chain.py — accepteert provider param (backward-compat) |
| 1A.10.1 | POST /api/v1/chat uitbreiden: query_mode parameter | ✅ Voltooid | 1u | 2026-06-11 | ChatRequest.query_mode default='documenten', backward-compat |
| 1A.10.2 | Multi-source retrieval: documenten + klant-systemen gecombineerd | ✅ Voltooid | 2u | 2026-06-11 | rag/multi_source.py — retrieve_multi_source() + MultiSourceChunk |
| 1A.10.3 | Bron-attributie in antwoord: 'Kennisbank' vs 'Exact/AFAS/SQL' | ✅ Voltooid | 1u | 2026-06-11 | rag/attribution.py — format_sources_for_prompt + build_source_list |
| 1A.10.4 | Chat-UI: BronBadge uitgebreid met systeem-icoon | ✅ Voltooid | 1.5u | 2026-06-11 | frontend/components/chat/bron-badge.tsx — BronBadge + BronBadgeList |
| 1A.11.1 | Data-classificatie: welke velden zijn AVG-persoonsgegevens | ✅ Voltooid | 1u | 2026-06-11 | SQL comment + classificatie in pii_filter.py docstring |
| 1A.11.2 | PII-filter: spaCy nl_core_news_sm detecteert + maskeert PII | ✅ Voltooid | 2u | 2026-06-11 | rag/pii_filter.py — regex (BSN/IBAN/email/telefoon/postcode/kenteken) + NER fallback |
| 1A.11.3 | Data-retentie: geïndexeerde data verwijderd na 90 dagen | ✅ Voltooid | 0.5u | 2026-06-11 | migrations/005_avg_compliance.sql — pg_cron, gesynchroniseerd_op kolom |
| 1A.11.4 | Audit-log: elke RAG-query op klant-systemen gelogd | ✅ Voltooid | 1u | 2026-06-11 | rag/audit_log.py + klant_audit_log tabel (AVG art. 30) |
| 1A.11.5 | VWO-addendum template voor klant-systeem-integratie | ⏳ Gepland | 1u | | AVG art. 28 — Word template klaar voor ondertekening |

#### FASE E — Monitoring & Definition of Done 🔄 IN UITVOERING (~8 uur)

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 1A.12.1 | Ollama resource-monitor: CPU/RAM/VRAM per minuut → Supabase | ✅ Gereed | 1u | ollama_metrics tabel + collector daemon (60s interval) |
| 1A.12.2 | RAG-kwaliteitsmetrics: retrieval-score, latentie, chunk-count per query | ✅ Gereed | 1u | rag_metrics tabel gevuld na elke query |
| 1A.12.3 | Admin-dashboard 'Ollama & RAG' (Next.js + Recharts) | ✅ Gereed | 2u | Model-status, sync-status, kwaliteitsgrafieken — alleen platform-admin |
| 1A.12.4 | Alerting: Ollama down → e-mail binnen 5 minuten | ✅ Gereed | 1u | n8n health-check workflow + Resend |
| 1A.13.1 | E2E test: Exact koppelen → sync → vraag → antwoord met bronnen | ⏳ Gepland | 1.5u | test_e2e_exact.py slaagt volledig |
| 1A.13.2 | Provider-switch test: OpenAI uit → Ollama neemt over (kwaliteit ≥ 3.5/5) | ✅ Gereed | 1u | select_provider() fallback bewezen in test_fase_e.py |
| 1A.13.3 | RLS-isolatietest: tenant A nooit chunks van tenant B | ✅ Gereed | 0.5u | Hard vereiste — pytest bewijs in test_fase_e.py |
| 1A.13.4 | Prestatie-benchmark: p95 < 8s bij 50 gelijktijdige queries | ⏳ Gepland | 1u | k6 load test — rapport opgeslagen |

---

### MODULE 2 — AI Kennisbank Zoeksysteem ⏳ GEPLAND

*(Start na Module 1A Fase E · ~25 uur)*

#### Backend & Datamodel

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 2.1.1 | Supabase tabel knowledge_items + FTS + pgvector + RLS | ✅ Gereed | 1u | 007_kennisbank.sql — knowledge_items, knowledge_categories, search_logs |
| 2.1.2 | Hybride search: vector similarity + full-text gecombineerd | ✅ Gereed | 2u | kennisbank/hybrid_search.py + search_knowledge_items() RPC |
| 2.1.3 | FastAPI GET /api/v1/search?q=&tags=&limit= | ✅ Gereed | 1.5u | api/kennisbank.py — volledige CRUD + search |
| 2.1.4 | Auto-tagging bij ingestion: GPT-4o-mini → 3–5 tags | ✅ Gereed | 1u | kennisbank/auto_tagger.py — LLM-provider agnostisch |
| 2.1.5 | Categoriestructuur: tenant definieert eigen categorieën | ✅ Gereed | 1u | knowledge_categories tabel + CRUD endpoints |

#### Content-beheer

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 2.2.1 | Artikel-editor: rich-text + tags + categorie + status | ✅ Gereed | 3u | article-editor.tsx — Tiptap-ready textarea + tags + categorie + status |
| 2.2.2 | Bulkimport: Excel/CSV → ingestion pipeline | ✅ Gereed | 2u | kennisbank/bulk_import.py — CSV + XLSX, auto-slug, auto-tag, embedding |
| 2.2.3 | Versiegeschiedenis per artikel | ✅ Gereed | 1.5u | knowledge_item_versions + GET /kennisbank/items/{id}/versions |
| 2.2.4 | Publicatiestatus: concept/gepubliceerd/gearchiveerd | ✅ Gereed | 1u | status CHECK + RLS-filter niet-editors |

#### Frontend Zoekervaring

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 2.3.1 | Zoekbalk met live suggestions (debounce 300ms) | ✅ Gereed | 2u | search-bar.tsx — debounce 300ms, dropdown suggesties |
| 2.3.2 | Filterbar: categorie, tag, datum | ✅ Gereed | 1u | filter-bar.tsx — categorie + tag-toggles + datum |
| 2.3.3 | Artikelweergave + gerelateerde artikelen (vector) | ✅ Gereed | 1.5u | [slug]/page.tsx — views++, gerelateerde artikelen via /search |
| 2.3.4 | Insluitbare widget (iframe / Web Component) | ✅ Gereed | 2u | widget/route.ts — iframe-embeddable zoek-widget |

#### Analytics

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 2.4.1 | Analytics: meest gezochte termen 30 dagen | ✅ Gereed | 1.5u | GET /kennisbank/analytics — top-terms + zero-result aggregatie |
| 2.4.2 | Artikelen zonder views signaleren | ✅ Gereed | 1u | articles_without_views in analytics endpoint |
| 2.4.3 | Zoekopdrachten zonder resultaat → CSV export | ✅ Gereed | 1u | GET /kennisbank/analytics/export — BOM-CSV download |

---

### MODULE 3 — AI Procesautomatisering Platform ⏳ GEPLAND

*(Start na Module 1A Fase E · ~35 uur)*

#### n8n Infrastructuur

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 3.1.1 | n8n workspace per tenant + subdomain routing | ✅ Gereed | 3u | n8n/client.py + n8n/workspace.py — N8nClient async wrapper |
| 3.1.2 | Tenant-activatie script: Stripe webhook → n8n workspace | ✅ Gereed | 2u | activate_tenant_workspace() + tenant_n8n_workspaces tabel |
| 3.1.3 | Template-bibliotheek: ≥ 5 workflow JSON exports | ✅ Gereed | 4u | 5 templates: factuurverwerking, klachten, lead, offerte, HR |
| 3.1.4 | Template-gallerij in dashboard: één-klik activatie | ✅ Gereed | 3u | WorkflowTemplateRegistry + Next.js gallerij-pagina |

#### Workflow Templates

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 3.2.1 | Template: Factuurverwerking (e-mail→OCR→GPT→Exact/AFAS) | ✅ Gereed | 4u | factuurverwerking.json — IMAP+OCR+GPT+Exact/AFAS routing |
| 3.2.2 | Template: Klachtenafhandeling (mail→ticket→GPT→routering) | ✅ Gereed | 3u | klachtenafhandeling.json — GPT BANT-urgentie + Supabase ticket |
| 3.2.3 | Template: Lead-intake (formulier→CRM→GPT kwalificatie) | ✅ Gereed | 3u | lead_intake.json — GPT BANT-score + HubSpot/Supabase routing |
| 3.2.4 | Template: Offerte-generator (CRM→GPT→Word→PDF→e-mail) | ✅ Gereed | 3u | offerte_generator.json + api/offerte.py (python-docx) |
| 3.2.5 | Template: HR-onboarding (AFAS→taken→mail→toegang) | ✅ Gereed | 3u | hr_onboarding.json — GPT onboardingplan + Supabase taken |

#### Dashboard & Monitoring

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 3.3.1 | Workflow-overzicht in dashboard | ✅ Gereed | 2u | workflows/page.tsx + GET /workflows (tenant-tag filter) |
| 3.3.2 | Workflow logs: laatste 50 runs per workflow | ✅ Gereed | 2u | [id]/runs/page.tsx + GET /workflows/{id}/runs |
| 3.3.3 | 'Activeer template' wizard (zonder n8n UI) | ✅ Gereed | 3u | POST /workflows/templates/{id}/activate + één-klik UI |
| 3.3.4 | Notificaties: workflow mislukt → e-mail + in-app | ✅ Gereed | 1.5u | POST /workflows/webhook/error + notifications tabel |

#### AI-nodes

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 3.4.1 | Centrale GPT-4o-mini node (tekst→JSON) | ✅ Gereed | 2u | GPT JSON-object nodes in alle 5 templates |
| 3.4.2 | OCR-node Azure Document Intelligence | ✅ Gereed | 2u | Azure Form Recognizer node in factuurverwerking.json |
| 3.4.3 | Run-limieten: Starter/Pro/Business afgedwongen | ✅ Gereed | 1.5u | n8n/templates.py RUN_LIMITS + check in activate + GET /usage |

---

### MODULE 4 — AI Functioneel Beheer-as-a-Service ✅ FASE A–C VOLTOOID

*(Commit: feat_module4 · 231/231 tests ✅)*

**Wat dit product doet:** AI ondersteunt functioneel beheerders en business-analisten bij hun dagelijkse werk — user stories schrijven, requirements opstellen, testscenario's genereren, impactanalyses uitvoeren en procesdocumentatie bijhouden. Geïntegreerd met Jira, Azure DevOps, Confluence en de bestaande kennisbank (Module 2).

**Stack uitbreiding:** GPT-4o + Jira REST API + Azure DevOps REST API + Confluence REST API + python-docx + bestaand RAG-systeem (Module 1A)

#### FASE A — Requirements & User Stories Engine (~22 uur)

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 4.1.1 | DB schema: fb_projecten, fb_items, fb_templates, fb_verzoeken + RLS | ✅ | 1.5u | supabase/migrations/009_fb_schema.sql |
| 4.1.2 | AI User Story Generator: vrije tekst → Als [rol] wil ik [actie] + acceptatiecriteria | ✅ | 2u | backend/fb/generators.py + POST /api/v1/fb/user-story |
| 4.1.3 | AI Requirements Analyzer: bedrijfsproces → functionele + niet-functionele requirements (MoSCoW) | ✅ | 2u | analyze_requirements() + POST /api/v1/fb/requirements |
| 4.1.4 | AI Acceptatiecriteria Generator: user story → Gherkin (Given/When/Then) | ✅ | 2u | generate_gherkin() + POST /api/v1/fb/gherkin |
| 4.1.5 | AI Impactanalyse: wijzigingsverzoek → betrokken systemen + risico's (RAG) | ✅ | 2.5u | analyze_impact() + RAG via retrieve_hybrid + POST /api/v1/fb/impact |
| 4.1.6 | AI Procesbeschrijving Generator: ruwe input → BPMN-tekst + swimlane | ✅ | 2u | generate_process_description() + POST /api/v1/fb/process |
| 4.1.7 | Template-bibliotheek: klant laadt eigen FB-templates | ✅ | 1.5u | GET/POST /api/v1/fb/templates + fb_templates tabel |
| 4.1.8 | Versie-beheer per item: elke AI-generatie als versie + vergelijking v1 vs v2 | ✅ | 2u | fb_item_versies tabel + PATCH /items/{id} versie-ophogen |
| 4.1.9 | Kwaliteitscheck: AI beoordeelt output op volledigheid + SMART-criteria | ✅ | 2u | quality_check() + POST /api/v1/fb/quality-check |
| 4.1.10 | Export naar Word (.docx): requirements-document in klant-opmaak | ✅ | 2.5u | backend/fb/export.py + GET /api/v1/fb/export |

#### FASE B — Integraties (Jira / Azure DevOps / Confluence) (~25 uur)

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 4.2.1 | Jira-connector: OAuth2 PKCE + API-wrapper (projects, issues, sprints) | ✅ | 2u | backend/fb/connectors.py JiraClient |
| 4.2.2 | Jira: gegenereerde user story → Issue (Story) met acceptatiecriteria | ✅ | 2u | JiraClient.push_item() + POST /items/{id}/push-jira |
| 4.2.3 | Jira: backlog inlezen → RAG-index (context bestaand werk) | ✅ | 2u | JiraClient.list_backlog() |
| 4.2.4 | Azure DevOps-connector: PAT auth + API-wrapper | ✅ | 2u | AzureDevOpsClient in connectors.py |
| 4.2.5 | Azure DevOps: user story → Work Item (User Story / PBI) | ✅ | 2u | AzureDevOpsClient.push_item() + POST /items/{id}/push-ado |
| 4.2.6 | Azure DevOps: Wiki-pagina aanmaken/bijwerken vanuit AI-procesbeschrijving | ✅ | 2u | AzureDevOpsClient.update_wiki() |
| 4.2.7 | Confluence-connector: API-token auth + pagina's lezen/schrijven | ✅ | 2u | ConfluenceClient in connectors.py |
| 4.2.8 | Confluence: AI-gegenereerde requirements-pagina aanmaken in klant-space | ✅ | 2u | ConfluenceClient.create_page() + POST /items/{id}/push-confluence |
| 4.2.9 | Confluence: documentatie inlezen → RAG-index (context impactanalyse) | ✅ | 2u | ConfluenceClient.list_space_pages() |
| 4.2.10 | Connector-dashboard: Jira/DevOps/Confluence koppelen via wizard | ✅ | 2u | frontend/app/dashboard/fb/connectors/page.tsx |
| 4.2.11 | Bi-directionele sync: statuswijziging Jira → AI ONE dashboard | ⏳ Gepland | 3u | Jira webhook → n8n → Supabase update |

#### FASE C — FB-werkruimte (Dashboard) (~20 uur)

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 4.3.1 | FB-dashboard pagina: projectenoverzicht per tenant | ✅ | 2u | frontend/app/dashboard/fb/page.tsx |
| 4.3.2 | Nieuw verzoek wizard: beschrijving → user story + requirements + testcases in één flow | ✅ | 3u | Ingebouwd in project-detail pagina (wizard tabs) |
| 4.3.3 | Item-editor: bewerk AI-output, versie-switcher | ✅ | 3u | frontend/app/dashboard/fb/items/[id]/page.tsx |
| 4.3.4 | Backlog-overzicht: alle FB-items per project | ✅ | 2u | frontend/app/dashboard/fb/projects/[id]/page.tsx + GET /fb/items |
| 4.3.5 | Impactanalyse-wizard: wijzigingsverzoek → betrokken requirements/systemen | ✅ | 3u | POST /fb/impact + wizard tab in project-detail |
| 4.3.6 | Rapportage: sprint-samenvatting, kwaliteitsscores → Word | ✅ | 3u | GET /fb/export + python-docx (fb/export.py) |
| 4.3.7 | Zoeken in FB-items via AI (RAG over requirements-database) | ⏳ Gepland | 2u | Module 2 Kennisbank-integratie |
| 4.3.8 | Notificaties: item klaar voor review → e-mail + in-app | ⏳ Gepland | 1u | Resend + Supabase realtime |
| 4.3.9 | Teams/Slack-integratie: AI-output sturen naar kanaal bij aanmaken | ⏳ Gepland | 1u | n8n webhook naar Teams/Slack |

#### FASE D — Plan-gating, Pricing & DoD (~8 uur)

| WBS-code | Taak | Status | Uren | Opmerkingen |
|----------|------|--------|------|-------------|
| 4.4.1 | Limieten: Starter max 50 FB-items/mnd, Pro max 500, Business onbeperkt | ✅ | 1u | backend/fb/limits.py + fb_usage tabel + GET /fb/usage |
| 4.4.2 | Prijspakket FB uitbreiden in Stripe: aparte FB-add-on OF opnemen in Bundel | ⏳ Gepland | 1u | Stripe product + pricing tabel aanpassen |
| 4.4.3 | E2E test: verzoek invoeren → user story → Jira Issue → Confluence pagina | ⏳ Gepland | 2u | pytest + Jira/Confluence sandbox |
| 4.4.4 | Kwaliteits-benchmark: 20 real-world FB-verzoeken scoren (volledigheid, testbaarheid) | ⏳ Gepland | 2u | Handmatig beoordelen door eigenaar (FA-expertise) |
| 4.4.5 | Pilot: één klant (voorkeur: IT-dienstverlener of MKB met Jira) 4 weken gratis | ⏳ Gepland | 1u | Pilot-overeenkomst + feedback-sessie |
| 4.4.6 | Case study schrijven: probleem → aanpak → resultaat → ROI | ⏳ Gepland | 1u | Word/Canva 2 pagina's |

---

## Fasegrenzen & goedkeuringen

| Fase | Voltooid op | Goedgekeurd door | Notities |
|------|-------------|------------------|----------|
| Module 0 — SaaS Fundament | 2026-06-11 | — | 15/15 items voltooid |
| Module 1 — Bedrijfsassistent | 2026-06-11 | — | 5/5 items voltooid |
| Module 1A Fase A | 2026-06-11 | — | 14/14 items voltooid |
| Module 1A Fase B | 2026-06-11 | — | 19/19 items voltooid |
| Module 1A Fase C | 2026-06-11 | — | 10/10 items voltooid |
| Module 1A Fase D | 2026-06-11 | — | 14/15 items voltooid (1A.11.5 = documentatie gepland) |
| Module 1A Fase E | ✅ Grotendeels gereed | fa_fase_e | 1A.13.1 + 1A.13.4 nog open |
| Module 2 — Kennisbank | ✅ Voltooid | feat_module2 | 161/161 tests ✅ |
| Module 3 — Procesautomatisering | ✅ Voltooid | feat_module3 | 190/190 tests ✅ |
| Module 4 — FB-as-a-Service | ✅ Fase A–C voltooid | feat_module4 | 231/231 tests ✅ · 4.2.11/4.3.7–9/4.4.2–6 nog open |

---

## Bekende openstaande punten

- Supabase project URL en keys nog niet ingevuld (wachten op provisioning)
- Stripe price IDs nog niet bekend (wachten op Stripe dashboard setup) — wordt uitgebreid bij Module 4 pricing
- Backend draait op Python 3.9 (systeem Python) — vereist `Optional[X]` syntax; gedocumenteerd in ADR
- Docker daemon niet beschikbaar lokaal — productie-Dockerfile niet lokaal getest
- Module 4 vereist Jira/Azure DevOps/Confluence sandbox-omgevingen voor E2E-testen (4.4.3) — tijdig regelen
- Module 4 Fase B (integraties): AFAS webhook-support moet per klant worden aangevraagd — vroeg in pilotgesprek opnemen
- Prijsstrategie Module 4: beslissen of FB-module een aparte add-on wordt (€199/mnd) of onderdeel van Bundel Business — zie 4.4.2
- Test-isolatie: app.dependency_overrides in test_chat.py + test_conversations.py — autouse fixture ruimt op na elke test (opgelost Fase D)

---

## Architectuurbeslissingen (ADR)

| Datum | Beslissing | Alternatieven overwogen | Reden keuze |
|-------|-----------|------------------------|-------------|
| 2026-06-11 | FastAPI (Python) voor backend | Node.js/Express, Bun | Python ecosysteem voor AI/ML integraties |
| 2026-06-11 | Supabase voor database + auth | Firebase, PlanetScale | Ingebouwde RLS, auth, realtime + pgvector |
| 2026-06-11 | n8n voor procesautomatisering | Zapier, Make | Self-hostable, gratis voor eigen gebruik |
| 2026-06-11 | Optional[X] i.p.v. X \| None | union pipe syntax | Systeem Python is 3.9; pipe syntax vereist 3.10+ |
| 2026-06-11 | `as never` cast op supabase .update() | @ts-expect-error | supabase-js v2 type-issue; runtime correct |
| 2026-06-11 | Next.js 15 + React 19 upgrade | Next.js 14 | useActionState vereist React 19 |
| 2026-06-11 | next.config.mjs i.p.v. .ts | TypeScript config | Next.js 14/15 ondersteunt geen .ts config |
| 2026-06-11 | Module 4 start na Module 1+1A | parallel bouwen | FB-module hergebruikt RAG-chain (1A.6.5) en klant_systeem_documents — afhankelijkheid |
| 2026-06-11 | Module 4 gebruikt BaseExtractor (1A.4.1) voor Jira/DevOps/Confluence | aparte extractor-laag | Hergebruik van bewezen patroon, consistente RAG-index |
| 2026-06-11 | get_llm_provider als FastAPI dependency (niet inline) | inline provider selectie | Testbaar via app.dependency_overrides; voorkomt network calls in unit tests |
