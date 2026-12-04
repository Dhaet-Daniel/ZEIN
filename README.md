# ZEIN — Zambia Economic Intelligence Network (MVP)

ZEIN is an **intelligence layer above existing institutional systems**. It does not replace
source systems; it integrates fragmented information, preserves provenance, models cross-sector
relationships and produces coordinated economic decision intelligence.

This repository is the **competition MVP** defined in `ZEIN_Solution_Architecture` v0.1
(2 December 2026), limited to the five approved components:

1. **FarmChain**
2. **MarketPulse**
3. **Economic Relationship Engine (ERE)**
4. **Forecasting Engine**
5. **Government Dashboard**

MineLocal, BorderFlow, Tourism Intelligence, Energy Intelligence and any other sector engine are
**deliberately not implemented**. The architecture is kept extensible for them, but they are out of
scope and absent from code and UI.

> **Data disclaimer.** The demo datasets are synthetic and generated for the prototype. They are
> not official Zambian statistics, and no institutional data-sharing agreement is implied.

---

## What is built

### Phase 1 — Data integration foundation (built first, as mandated)

- Source and dataset registry with ownership, classification, refresh cadence and synthetic-data flags.
- Controlled CSV upload with a preserved raw batch, content hash and immutable batch reference.
- Schema-level validation (required columns) and row-level validation (types, ranges, geography/
  commodity/market codes, dates, status values, units, currency, duplicates).
- Quarantine/reject workflow with reason codes; valid rows are not blocked by unrelated row errors.
- Standardisation into canonical indicators, units, geographies, commodities, markets and periods.
- Every curated observation carries source, dataset, dataset version, ingestion job, raw row and
  transformation history.
- Duplicate detection using natural keys prevents duplicate accepted observations.
- Freshness and staleness tracking by dataset.
- Quality-issue workflow and an append-only audit trail.

### Phase 2 — FarmChain

Production, area, derived yield, rainfall/temperature, food-security **component** signals (no
unapproved composite index), rolling 12-month surplus/deficit with the formula and inputs
disclosed, and evidence-linked distribution **options** labelled for human review. Storage returns
an explicit "not available" state because no storage dataset is integrated.

### Phase 3 — MarketPulse

Prices with unit/currency preserved, trends with a defined aggregation, like-for-like comparison,
availability, demand, potential market-gap signals (not profitability claims), and price forecasts.
Incomparable units are never silently combined.

### Phase 4 — Economic Relationship Engine

Explicit, versioned relationship definitions with evidence, confounders, limitations and validation
state. Lag-aligned statistical association is computed per district and pooled. **Correlation is
never presented as causation**; hypotheses are distinguished from evaluated links.

### Phase 5 — Forecasting Engine

Naive, moving-average and linear-trend baselines, time-aware holdout backtesting, comparison against
the naive baseline, model versioning, data-cutoff and input-series hashing for reproducibility,
residual-based intervals (never an unsupported confidence percentage), and withholding of forecasts
when data is insufficient.

### Phase 6 — Government Dashboard

A React + TypeScript + Tailwind presentation client with Overview, FarmChain, MarketPulse, Economic
Relationships, Forecasts, Alerts/Reports and Data Integration views. The dashboard contains **no
economic business rules**: it renders API output and composes presentation-only views.

---

## Quick start

### Backend (FastAPI)

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- API docs: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health>
- On first start the app seeds reference data/users and **ingests the five demo datasets through the
  real ingestion pipeline**, then creates two baseline forecasts. This is controlled by
  `ZEIN_AUTOLOAD_DEMO` (default `true`).

### Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The frontend expects the API at
`http://localhost:8000/api/v1` by default (override with `VITE_API_BASE`).

### Regenerate the synthetic datasets

```powershell
& backend\.venv\Scripts\python.exe datasets\generate_samples.py
```

The generator is seeded and deterministic. It intentionally includes a handful of invalid rows and
one duplicate to demonstrate quarantine and duplicate detection.

---

## Demo accounts

All passwords are for the competition prototype only.

| Role | Email | Password |
|---|---|---|
| Platform Administrator | `admin@zein.gov.zm` | `Admin123!` |
| Institutional Data Steward | `steward@agriculture.gov.zm` | `Steward123!` |
| Institutional Data Contributor | `contributor@agriculture.gov.zm` | `Contributor123!` |
| Government Decision Maker | `decision@zein.gov.zm` | `Decision123!` |
| Government Analyst | `analyst@zein.gov.zm` | `Analyst123!` |
| Model/Data Analyst | `modeler@zein.gov.zm` | `Model123!` |
| Auditor / Read-only Reviewer | `auditor@zein.gov.zm` | `Auditor123!` |

Use **Analyst** or **Decision Maker** to explore intelligence; **Model Analyst** to run forecasts;
**Data Steward/Admin** to ingest; **Auditor** to review the audit trail.

---

## Definition-of-success walkthrough

1. **Three+ fragmented datasets uploaded** — five demo datasets are ingested: rainfall/temperature,
   crop production, retail prices, consumer demand and market availability. Use *Data Integration →
   Load demo datasets* (admin) to re-run ingestion through the pipeline.
2. **ZEIN validates and standardises them** — inspect the ingestion job, quality issues,
   quarantined raw rows and dataset versions.
3. **Lineage preserved** — every observation exposes its source row, transformations, batch hash,
   dataset version and ingestion job.
4. **FarmChain intelligence** — production/area/yield, weather, food-security component signals,
   rolling surplus/deficit with formula and distribution options.
5. **MarketPulse intelligence** — prices, availability, demand, comparability and market-gap signals.
6. **ERE discovers and explains relationships** — rainfall → production → availability → price with
   lag, evidence, confounders, limitations and a no-causation policy.
7. **Forecasting generates future estimates** — versioned runs with backtest metrics, intervals and
   reproducibility metadata.
8. **Government Dashboard unifies it** — the Overview composes all components into one workflow.

---

## Repository structure

```
ZEIN/
├─ backend/                 FastAPI modular monolith
│  ├─ app/
│  │  ├─ main.py            app wiring + startup demo bootstrap
│  │  ├─ store.py           repository contract + JSON implementation + backend switch
│  │  ├─ postgres_store.py  PostgreSQL/Supabase implementation of the same contract
│  │  ├─ postgres_schema.py migration runner helper
│  │  ├─ security.py        JWT auth + RBAC
│  │  ├─ seed.py            reference data, users, sources, ERE catalogue, models
│  │  ├─ demo.py            idempotent demo ingestion + forecast bootstrap
│  │  ├─ analytics/         shared data frame helpers, ERE analysis, forecasting
│  │  └─ modules/
│  │     ├─ identity/       login, current user, reference catalogue
│  │     ├─ governance/     source/dataset registry, ingestion, validation, lineage, freshness
│  │     ├─ farmchain/      agricultural intelligence
│  │     ├─ marketpulse/    market intelligence
│  │     ├─ ere/            relationship catalogue + evaluations
│  │     ├─ forecasting/    forecast runs + evaluation
│  │     └─ dashboard/      presentation aggregation only
│  └─ tests/                32 automated tests across all phases + RBAC
├─ frontend/                React + TS + Tailwind (Vite)
├─ datasets/
│  ├─ generate_samples.py   deterministic synthetic data generator
│  └─ sample/               five demo CSVs
├─ db/
│  └─ migrations/
│     └─ 0001_init.sql      PostgreSQL/Supabase schema, indexes and views
├─ scripts/
│  ├─ dev.ps1               start API + dashboard
│  └─ init_postgres.py      apply the schema to Supabase/PostgreSQL
├─ docs/
│  ├─ BUILD_PLAN.md         phase plan vs architecture exit gates
│  ├─ TEAM_TASKS.md         task breakdown for 5 developers
│  ├─ DB_INTEGRATION.md     repository contract, mapping and acceptance tests
│  ├─ SUPABASE_SETUP.md     step-by-step PostgreSQL/Supabase setup and hardening
│  └─ DEMO_SCRIPT.md        5-minute competition walkthrough
├─ docker-compose.yml
└─ README.md
```

---

## Persistence: JSON or PostgreSQL/Supabase

All services depend only on the `Store` repository contract in `backend/app/store.py`. Two
implementations are provided and selected with `ZEIN_STORE`:

- **`json` (default)** — persists to `backend/data/store.json`; zero external dependencies, used
  for local development and the test suite.
- **`postgres`** — `backend/app/postgres_store.py`, a PostgreSQL/Supabase implementation of the
  same method surface. Selected when `ZEIN_STORE=postgres` and `ZEIN_DATABASE_URL` is set.

The schema lives in `db/migrations/0001_init.sql` (25 tables, constraints/indexes, typed views)
and is applied with `scripts/init_postgres.py`. See **`docs/SUPABASE_SETUP.md`** for the full
walkthrough and **`docs/DB_INTEGRATION.md`** for the mapping, natural keys and acceptance tests.

Each table stores the canonical record in `data jsonb` (so the API contract is preserved exactly)
plus typed generated columns and views for SQL querying. The docx's domain observation tables
(`weather_observations`, `agriculture_observations`, `market_observations`) are exposed as views
over the single canonical `observations` table the code actually uses.

### Quick start against Supabase

```powershell
$env:ZEIN_DATABASE_URL = "postgresql://.../postgres?sslmode=require"
backend\.venv\Scripts\python.exe scripts\init_postgres.py --reset

$env:ZEIN_STORE = "postgres"
$env:ZEIN_DB_SCHEMA = "zein"
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

---

## Testing

```powershell
cd backend
$env:ZEIN_AUTOLOAD_DEMO="true"
.\.venv\Scripts\python.exe -m pytest -q
```

Coverage includes Phase 1 validation/lineage/duplicate detection, all domain endpoints, ERE
no-causation policy, forecast backtesting/versioning, dashboard composition, and RBAC (401/403,
role-scoped writes, audit access).

Frontend type-check + production build:

```powershell
cd frontend
npm run build
```

---

## Docker

Docker files are provided for convenience (Docker was not available in the authoring environment,
so they are untested there):

```powershell
docker compose up --build
```

- API: <http://localhost:8000>
- Dashboard: <http://localhost:4173>

The database service is intentionally **not** containerised: use Supabase (or point
`ZEIN_DATABASE_URL` at any PostgreSQL instance). With no `ZEIN_STORE` set, the backend uses the
JSON store inside the container volume.

---

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `ZEIN_STORE` | `json` | Persistence backend: `json` or `postgres` |
| `ZEIN_DATABASE_URL` | — | PostgreSQL/Supabase DSN (required when `ZEIN_STORE=postgres`) |
| `ZEIN_DB_SCHEMA` | `zein` | Schema holding the ZEIN tables |
| `ZEIN_DB_POOL_MIN` / `ZEIN_DB_POOL_MAX` | `1` / `10` | Connection pool bounds |
| `ZEIN_DATA_DIR` | `backend/data` | JSON store and raw batch directory |
| `ZEIN_AUTOLOAD_DEMO` | `true` | Ingest demo datasets and create forecasts on first start |
| `ZEIN_DEMO_DATASETS_DIR` | `datasets/sample` | Location of demo CSVs |
| `ZEIN_JWT_SECRET` | 32+ char demo secret | HS256 signing key; override with a random value in any real deployment |
| `ZEIN_CORS_ORIGINS` | localhost + 127.0.0.1 dev origins | Allowed frontend origins |
| `VITE_API_BASE` (frontend) | `http://localhost:8000/api/v1` | API base URL |

---

## API error format

Every failure (401/403/404/405/409/422/500) returns one JSON envelope so clients
handle errors uniformly:

```json
{
  "error": {
    "status": 403,
    "code": "FORBIDDEN",
    "message": "Your role is not permitted to perform this action",
    "details": { "required_roles": ["admin", "auditor"], "role": "analyst" },
    "path": "/api/v1/audit-events",
    "timestamp": "2026-12-02T19:00:00Z"
  }
}
```

`code` is a stable machine-readable identifier; `details` is optional and carries
validation failures, the required roles for a denial, or other structured context.
The frontend surfaces `message` to users and keeps `code`/`details` for diagnostics.

---

## Explicit non-goals in this MVP

- No MineLocal, BorderFlow, Tourism, Energy or other sector engines.
- No real-time/streaming ingestion claims.
- No autonomous government decisions, stock movements or price-setting.
- No unvalidated National Food Security Index (component signals only).
- No district downscaling beyond source-supported resolution.
- No production database hardening yet (RLS/roles, backup/restore, query-plan review).
