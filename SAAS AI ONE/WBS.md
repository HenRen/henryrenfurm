# WBS.md — AI ONE
Work Breakdown Structure — gedetailleerde taaklijst per module
Laatste update: 2026-06-11
Versie: 1.0.0

> Zie [PLANNING.md](PLANNING.md) voor voortgangsstatus en fasegrenzen.

---

## MODULE 1A — Ollama LLM + RAG Klant-systemen

**Positie:** Aanvulling op Module 1 (Bedrijfsassistent) · komt vóór Module 2 (Kennisbank)
**Stack:** Ollama · llama3.2:8b · nomic-embed-text · Exact Online · AFAS · Microsoft 365 · SQL · n8n · FastAPI · Supabase pgvector
**Totaal:** 5 fasen · 13 deliverables · 54 taken · ~84 uur

### Context

WBS 1A voegt twee fundamentele capabilities toe die Module 1 niet heeft:

1. **Volledig lokale LLM-engine** op basis van Ollama — klant-data verlaat het netwerk nooit (on-premise of dedicated VPS per klant)
2. **RAG-systeem voor gestructureerde klant-systemen** — ERP (Exact Online, AFAS), Microsoft 365, SQL-databases

De bestaande OpenAI-keten blijft volledig intact. Een abstractielaag (1A.9) zorgt dat alle bestaande code automatisch kan kiezen tussen OpenAI en Ollama — geen breaking changes in Module 0, 1, 2 of 3.

| Situatie | Ollama (lokaal) | OpenAI (cloud) |
|----------|-----------------|----------------|
| Data-gevoeligheid | Klant-data (ERP, HR, financieel) — data verlaat nooit de server | Publieke of niet-gevoelige kennisbank-documenten |
| Klant-eis | On-premise of EU-only verwerking vereist | Geen bijzondere data-eisen |
| Kosten | Gratis na hardware/VPS — geen per-token kosten | Pay-per-use, schaalbaar |
| Kwaliteit | Goed (llama3.2:8b) | Beste kwaliteit (GPT-4o) |
| Fallback | → OpenAI indien Ollama down | Primair, geen fallback nodig |

Hardware-minimum: 16GB RAM, 8-core CPU, 50GB schijf. GPU optioneel maar 3–5x sneller.
Aanbevolen productie: Hetzner CX52 (~€65/maand per klant, 32GB RAM).

---

### FASE A — Ollama Installatie & Basis LLM-engine
**Weken 1–2 · ~12 uur**

#### 1A.1 — Server-infrastructuur

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.1.1 | Hardware-assessment: minimumvereisten vaststellen (RAM, VRAM, CPU/GPU) | Specificatie-document: welke klant-systemen voldoen | Eigen analyse + Ollama docs | 1u |
| 1A.1.2 | Deployment-mode vastleggen: lokaal bij klant (on-premise) OF managed VPS per klant | Beslisdocument: deployment-strategie per klantsegment | Vergelijkingsmatrix | 0.5u |
| 1A.1.3 | Ollama installeren op Ubuntu 22.04 LTS | `ollama serve` actief op poort 11434 | Ollama installer script | 1u |
| 1A.1.4 | Ollama als systemd-service: autostart, restart-on-failure, logging | `ollama.service` actief via `systemctl status ollama` | systemd unit file | 0.5u |
| 1A.1.5 | Firewall: poort 11434 alleen bereikbaar voor eigen backend | `ufw allow from [backend-IP] to any port 11434` | ufw / iptables | 0.5u |

#### 1A.2 — Modellen downloaden & beheren

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.2.1 | Primair model: llama3.2:8b (8B params, NL-capabel, past in 8GB RAM) | `ollama list` toont llama3.2:8b | `ollama pull llama3.2:8b` | 0.5u |
| 1A.2.2 | Embedding-model: nomic-embed-text (768-dim, volledig lokaal) | `ollama list` toont nomic-embed-text | `ollama pull nomic-embed-text` | 0.5u |
| 1A.2.3 | Alternatief model: mistral:7b (backup voor zwaardere taken) | Model beschikbaar als fallback | `ollama pull mistral:7b` | 0.5u |
| 1A.2.4 | model_manager.py: download/update/verwijder modellen via Python | `model_manager.py` met pull/list/delete functies | Python + Ollama REST API | 1u |
| 1A.2.5 | Modelfile voor klant-specifieke system prompt (Ollama Modelfile syntax) | Custom model 'klant-assistent' geregistreerd in Ollama | Ollama Modelfile | 1u |

#### 1A.3 — Ollama API-abstractielaag (Python)

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.3.1 | OllamaClient klasse: wraps Ollama REST API (/api/generate, /api/chat, /api/embeddings) | `ollama_client.py` met typed methods: generate(), chat(), embed() | Python + httpx (async) | 2u |
| 1A.3.2 | Streaming response: SSE van Ollama doorsturen naar FastAPI client | `generate_stream()` yield-functie werkend | Python async generator | 1u |
| 1A.3.3 | Timeout & retry-logica: max 120s timeout, 3 retries met exponential backoff | Geen crashende requests bij langzame modellen | Python tenacity library | 0.5u |
| 1A.3.4 | Health-check endpoint: GET /api/ollama/health → model-status + VRAM-gebruik | JSON response met model-status en resource-gebruik | ollama REST + psutil | 0.5u |

---

### FASE B — RAG-systeem voor Klant-systemen Uitlezen
**Weken 2–5 · ~28 uur**

#### 1A.4 — Data-extractors per klant-systeem

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.4.1 | BaseExtractor abstracte klasse: interface `extract() → List[Document]` | `base_extractor.py` met abstract methodes + Document dataclass | Python ABC + dataclasses | 1u |
| 1A.4.2 | Extractor: Exact Online — verkooporders, facturen, grootboek, relaties | `exact_extractor.py` haalt Exact-data op → Document objecten | Exact Online REST API v1 + OAuth2 | 3u |
| 1A.4.3 | Extractor: AFAS — medewerkers, verlof, projecten, uren | `afas_extractor.py` met App Connector authenticatie | AFAS REST API + App token | 3u |
| 1A.4.4 | Extractor: Microsoft 365 — SharePoint + Exchange documenten, e-mails, agenda | `m365_extractor.py` via Microsoft Graph API | Microsoft Graph SDK (hergebruik WBS 1.2.3 OAuth2) | 2u |
| 1A.4.5 | Extractor: SQL-databases (PostgreSQL, MySQL, MSSQL) | `sql_extractor.py` met schema-discovery + row-to-text | SQLAlchemy + pyodbc | 2u |
| 1A.4.6 | Extractor: REST API generiek — klant-specifieke API's via YAML-configuratie | `generic_api_extractor.py` leest `api_config.yaml` | Python + PyYAML + httpx | 2u |
| 1A.4.7 | Extractor-registry: tenant_id → [ExtractorConfig] | `extractor_registry.py`: centraal overzicht per klant | Python dict + Supabase tabel | 1u |

#### 1A.5 — Document-verwerkingspipeline (Ollama-variant)

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.5.1 | Document-normalizer: ruwe extractor-output → gestandaardiseerde Document objecten | `normalize_document()`: titel, inhoud, bron, metadata, timestamp | Python dataclasses | 1u |
| 1A.5.2 | Chunking-strategie voor gestructureerde data (per record, per tabel-rij, per veld-groep) | `chunk_structured()` splits ERP-records anders dan vrije tekst | Python + tiktoken | 1.5u |
| 1A.5.3 | Embedding met nomic-embed-text via Ollama (lokaal) | `embed_with_ollama()` → 768-dim vectoren | OllamaClient (1A.3.1) | 1u |
| 1A.5.4 | Supabase tabel: klant_systeem_documents + HNSW-index + RLS | Tabel aangemaakt, index op embedding, RLS actief | Supabase pgvector SQL-migratie | 1u |
| 1A.5.5 | Deduplicatie: hash(tenant_id + bron_systeem + record_id + content) | Gewijzigde records herverwerkt, ongewijzigde overgeslagen | Python hashlib + Supabase upsert | 1u |
| 1A.5.6 | Verwijdering-sync: niet meer bestaande records → soft-delete → hard-delete na 30 dagen | `actief=false` kolom + cleanup | Python set-vergelijking + Supabase update | 1u |

**Schema `klant_systeem_documents`:**
```sql
id             uuid PRIMARY KEY,
tenant_id      uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
bron_systeem   text NOT NULL,  -- 'exact_online' | 'afas' | 'm365' | 'sql' | 'api'
record_id      text NOT NULL,
content        text NOT NULL,
metadata       jsonb DEFAULT '{}',
embedding      vector(768),
actief         boolean DEFAULT true,
gesynchroniseerd_op  timestamptz DEFAULT now()
-- HNSW index op embedding
-- RLS: my_tenant_id() filter op tenant_id
```

#### 1A.6 — Retrieval-engine voor klant-systemen

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.6.1 | Model-router: taak-type + klant-plan → model-keuze (snel/licht vs nauwkeurig/zwaar) | `model_router.py`: strategy pattern | Python | 1u |
| 1A.6.2 | Retrieval: vraag embedden → cosine similarity → top-10 chunks gefilterd op tenant | `retrieve_klant_systeem()` | Supabase RPC match_klant_docs + OllamaClient | 1.5u |
| 1A.6.3 | Hybride retrieval: vector similarity + keyword-filter op metadata | `retrieve_hybrid()` accepteert `metadata_filter` dict | Supabase pgvector + JSONB filter | 1.5u |
| 1A.6.4 | Re-ranking: top-10 → top-3 via cross-encoder (lokaal, geen API) | `rerank()` sorteert op semantische relevantie | ms-marco-MiniLM-L-6-v2, sentence-transformers | 2u |
| 1A.6.5 | RAG-chain: vraag + top-3 chunks → Ollama → antwoord met bronverwijzing | `generate_klant_antwoord()`: antwoord + bronlijst (systeem + record-ID) | OllamaClient + retrieval | 1.5u |
| 1A.6.6 | Hallucination-guard: antwoord alleen op basis van opgehaalde chunks | `guard_prompt.txt` + verificatie-stap | Prompt engineering + Python | 1u |

---

### FASE C — Synchronisatie, Scheduling & Beheer
**Weken 4–6 · ~16 uur**

#### 1A.7 — Sync-scheduler & orchestratie

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.7.1 | n8n workflow: dagelijkse full-sync per klant-systeem (trigger 02:00) | n8n workflow JSON: cron → extractor → pipeline → log | n8n + FastAPI webhook (hergebruik Module 3) | 2u |
| 1A.7.2 | n8n workflow: real-time delta-sync bij webhook van bronsysteem | n8n workflow JSON: webhook trigger → delta-ingestion | n8n webhook node + FastAPI | 2u |
| 1A.7.3 | Supabase tabel: klant_sync_runs (status per sync-run) | Tabel bijgehouden na elke run | SQL-migratie + FastAPI | 1u |
| 1A.7.4 | Fout-handling sync: mislukte records in klant_sync_errors + retry (max 3x) | Fouten zichtbaar in admin-dashboard, automatisch herproefd | Python + Supabase | 1u |
| 1A.7.5 | Rate-limiter voor extractors: Exact Online API-limiet (5000 req/dag) | `rate_limiter.py` met per-tenant API-counter | Python + Supabase teller | 1u |

#### 1A.8 — Klant-systeem configuratie (dashboard)

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.8.1 | Dashboard-pagina 'Systemen koppelen': systeemkeuze + credential-invoer | `/dashboard/systemen` live in Next.js | Next.js + Supabase (AES-256 encrypted credentials) | 3u |
| 1A.8.2 | Credentials veilig opslaan: AES-256 encryptie, decryptie alleen in backend | `credentials_encrypted BYTEA` — key in server-side env | Python cryptography library + Supabase | 1.5u |
| 1A.8.3 | Sync-overzicht in dashboard: laatste sync, records geïndexeerd, status, volgende sync | Next.js pagina met live-status polling | Next.js + klant_sync_runs | 2u |
| 1A.8.4 | 'Test verbinding' knop: credentials valideren vóór opslaan | Verbindingstest resultaat direct getoond | Next.js + FastAPI `/api/v1/systemen/test-verbinding` | 1u |
| 1A.8.5 | Data-preview: klant ziet geïndexeerde records (geanonimiseerde samenvatting) | Preview: brontype + record-count + laatste update | Next.js + Supabase query (alleen metadata) | 1.5u |

---

### FASE D — Integratie met Bestaand SaaS Platform
**Weken 5–8 · ~20 uur**

#### 1A.9 — LLM-provider abstractor (OpenAI ↔ Ollama switch)

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.9.1 | BaseLLMProvider abstracte klasse: complete(), embed(), stream() | `llm_provider.py` | Python ABC | 1u |
| 1A.9.2 | OpenAIProvider: wraps bestaande OpenAI-aanroepen (WBS 1.1.x) | `openai_provider.py` — backward-compatible | openai SDK (bestaand) | 1u |
| 1A.9.3 | OllamaProvider: wraps OllamaClient (1A.3.1) in dezelfde interface | `ollama_provider.py` — plug-in vervanging | OllamaClient (1A.3.1) | 1u |
| 1A.9.4 | Provider-selector: klant-plan + data-gevoeligheid + Ollama-beschikbaarheid | `provider_selector.py` met fallback (Ollama down → OpenAI) | Python strategy + health-check | 1.5u |
| 1A.9.5 | Refactor WBS 1.1.7 (generate_answer) naar LLMProvider interface | Bestaande chat werkt ongewijzigd, nu via abstractor | Refactor — geen nieuwe features | 1.5u |
| 1A.9.6 | Refactor WBS 1.1.3/1.1.4 (embedding) naar LLMProvider.embed() | Embeddings via OpenAI én nomic-embed-text | Refactor — geen nieuwe features | 1u |

> **Hard stop:** 1A.9.5 en 1A.9.6 mogen alleen worden uitgevoerd als alle bestaande smoke-tests slagen vóór én ná de refactor.

#### 1A.10 — Chat-endpoint uitbreiding: klant-systemen als kennisbron

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.10.1 | POST /api/v1/chat uitbreiden met `query_mode` parameter | Backward-compatible: `'documenten' \| 'klant_systemen' \| 'beide'` | FastAPI route update | 1u |
| 1A.10.2 | Multi-source retrieval: documenten (WBS 1.1.4) + klant-systemen (1A.5.4) | `retrieve_multi_source()` met bron-label per chunk | Python + twee Supabase queries | 2u |
| 1A.10.3 | Bron-attributie in antwoord: 'Kennisbank' vs 'Exact/AFAS/SQL' | Gesorteerde bronlijst met systeem-naam + record-ID | Prompt engineering + Python | 1u |
| 1A.10.4 | Chat-UI: BronBadge uitgebreid met systeem-icoon (Exact/AFAS/SharePoint) | UI-component met iconografie per systeem | Next.js + TailwindCSS | 1.5u |

#### 1A.11 — Privacy, beveiliging & AVG-compliance

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.11.1 | Data-classificatie per bronsysteem: welke velden zijn AVG-persoonsgegevens | Classificatie-matrix: bron → velden → categorie | Handmatige analyse + Supabase metadata | 1u |
| 1A.11.2 | PII-filter: spaCy nl_core_news_sm detecteert + maskeert PII in chunks | `pii_filter.py`: regex + NER-model | Python spaCy + regex | 2u |
| 1A.11.3 | Data-retentie: geïndexeerde data verwijderd na 90 dagen zonder sync | Supabase pg_cron: dagelijks cleanup op `gesynchroniseerd_op` | Supabase pg_cron | 0.5u |
| 1A.11.4 | Audit-log: elke RAG-query op klant-systemen gelogd | `klant_audit_log` tabel (AVG art. 30) | Supabase SQL + FastAPI middleware | 1u |
| 1A.11.5 | VWO-addendum template voor klant-systeem-integratie | Word template klaar voor ondertekening (AVG art. 28) | Word template | 1u |

---

### FASE E — Admin, Monitoring & Definition of Done
**Weken 7–8 · ~8 uur**

#### 1A.12 — Monitoring & observability

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.12.1 | Ollama resource-monitor: CPU/RAM/VRAM per minuut → Supabase time-series | `ollama_metrics` tabel + collector daemon (60s interval) | Python psutil + Supabase | 1u |
| 1A.12.2 | RAG-kwaliteitsmetrics: retrieval-score, latentie, chunk-count per query | `rag_metrics` tabel gevuld na elke query | FastAPI middleware + Supabase | 1u |
| 1A.12.3 | Admin-dashboard 'Ollama & RAG' (Next.js + Recharts): model-status, sync-status, kwaliteit | Dashboard-pagina live, alleen platform-admin | Next.js + Supabase + Recharts | 2u |
| 1A.12.4 | Alerting: Ollama down → e-mail binnen 5 minuten | n8n health-check workflow + Resend e-mail | n8n + OllamaClient health-check | 1u |

#### 1A.13 — Definition of Done & integratie-verificatie

| WBS-code | Taak | Deliverable | Tech | Uren |
|----------|------|-------------|------|------|
| 1A.13.1 | E2E test: Exact koppelen → sync → vraag → antwoord met Exact-bronvermelding | `test_e2e_exact.py` slaagt volledig | pytest + testdata | 1.5u |
| 1A.13.2 | Provider-switch test: OpenAI uit → Ollama neemt over, kwaliteit ≥ 3.5/5 | Testrapport: kwaliteitsscore gedocumenteerd | Handmatig + pytest | 1u |
| 1A.13.3 | RLS-isolatietest: tenant A kan nooit chunks van tenant B opvragen | pytest: twee tenants, cross-query returnt leeg | pytest + Supabase testaccounts | 0.5u |
| 1A.13.4 | Prestatie-benchmark: 50 gelijktijdige queries, p95 < 8s op llama3.2:8b | Benchmark-rapport: latentie-grafiek opgeslagen | k6 load test | 1u |

---

### Urenoverzicht Module 1A

| Fase | Focus | Uren | Cumulatief |
|------|-------|------|-----------|
| Fase A (weken 1–2) | Ollama installatie, modellen, API-abstractielaag | ~12u | ~12u |
| Fase B (weken 2–5) | Extractors, verwerkingspipeline, retrieval-engine | ~28u | ~40u |
| Fase C (weken 4–6) | Sync-scheduler, n8n, dashboard systemen koppelen | ~16u | ~56u |
| Fase D (weken 5–8) | LLMProvider abstractor, chat-endpoint, UI, AVG | ~20u | ~76u |
| Fase E (weken 7–8) | Monitoring, admin-dashboard, E2E tests, benchmarks | ~8u | ~84u |

**Totaal: ~84 uur in 8 weken (~10.5 uur/week)**

> Fase D vereist dat Module 1 volledig af is. Start Fase D pas na voltooiing WBS 1.x.

### Risico's & mitigaties

| Risico | Kans | Mitigatie | Fase |
|--------|------|-----------|------|
| llama3.2:8b te langzaam (>10s p95) | Middel | GPU inschakelen of upgrade naar GPU-server; fallback OpenAI | A |
| Exact Online API-limiet (5000 req/dag) | Middel | Rate-limiter (1A.7.5) + delta-sync na eerste full-sync | C |
| AFAS App Connector vereist whitelisting door klant IT | Hoog | Vroeg aankaarten in pilotgesprek; alternatieven: CSV-export, SQL-direct | B |
| PII-filter mist persoonsgegevens in NL ERP-data | Middel | Per-veld configuratie: klant geeft aan welke velden uitgesloten worden | B/D |
| Refactor 1A.9.5 introduceert regressie in Module 1 | Laag | Alle smoke-tests slagen vóór én ná — hard stop criterium | D |
| Credential-encryptie sleutel kwijt | Laag | Sleutel in Doppler/AWS Secrets Manager; backup-procedure gedocumenteerd | C |
| Ollama-service down bij klant | Middel | Automatische fallback OpenAI via provider-selector; alert 5 min (1A.12.4) | D/E |

### Architectuurdiagram na Module 1A

```
EINDGEBRUIKER (browser → Next.js dashboard)
         │  chat-request (query_mode: 'beide')
         ▼
  FastAPI /api/v1/chat  ◄──── JWT auth (tenant_id)
         │
  LLMProvider Selector (1A.9.4)
    ┌────┴────┐
    ▼         ▼
  Ollama     OpenAI    ← automatische failover
  llama3.2   GPT-4o
    │         │
  Multi-Source Retrieval (1A.10.2)
    ┌─────────┴──────────────┐
    ▼                        ▼
  documents tabel          klant_systeem_documents tabel
  (Module 1 — PDF/Word)    (Module 1A — ERP/M365/SQL)
  nomic-embed 768-dim      nomic-embed 768-dim (lokaal)
         ▲                        ▲
         │                   n8n Sync Scheduler
         │              ┌────────┴────────┐
         │              ▼                 ▼
  SharePoint/Drive   Exact Online   AFAS   SQL-DB
  (WBS 1.2.3)        Extractor     Extractor  Extractor
```

### Koppelingskaart met bestaand platform

Alle koppelingen zijn backward-compatible. Geen breaking changes in Module 0, 1, 2 of 3.

| 1A-item | Integreert met (bestaand) | Hergebruikt | Uitgebreid |
|---------|--------------------------|-------------|-----------|
| 1A.3 OllamaClient | WBS 1.1.7 (generate_answer) | RAG-chain structuur | Nieuwe provider: Ollama |
| 1A.4.4 M365-extractor | WBS 1.2.3 (SharePoint-sync) | Graph API OAuth2 auth | E-mail + agenda extraction |
| 1A.5.3 Ollama embeddings | WBS 1.1.3 (text-embedding-3-small) | Zelfde chunk-formaat | nomic-embed-text (768-dim) |
| 1A.5.4 Supabase tabel | WBS 1.1.4 (documents tabel) | pgvector + RLS patroon | Nieuwe tabel: klant_systeem_documents |
| 1A.7.1/2 Sync n8n | Module 3 (n8n workflows) | Bestaande n8n workspace | Nieuwe workflows: extractors als nodes |
| 1A.8.1 Dashboard systemen | Module 0 (Next.js dashboard) | Auth + routing | Nieuwe pagina: /dashboard/systemen |
| 1A.9 LLMProvider | WBS 1.1.7/1.1.3 (Module 1) | Bestaande aanroep-structuur | Refactor naar interface |
| 1A.10 Chat-endpoint | WBS 1.1.8 (POST /api/v1/chat) | JWT-auth + tenant-isolatie | query_mode + multi-source retrieval |
| 1A.10.4 Chat-UI bronnen | WBS 1.3.2 (BronBadge component) | Accordeon-component | Systeem-icoon toegevoegd |

---

*WBS 1A — Ollama LLM + RAG Klant-systemen · Versie 1.0 · Juni 2026*
