# ZEIN MVP — Build Plan and Phase Gates

Source of truth: `ZEIN_Solution_Architecture` v0.1 (2 December 2026).
Scope lock: FarmChain, MarketPulse, ERE, Forecasting Engine, Government Dashboard. Phase 1
(integration foundation) precedes dashboard development, as mandated.

Legend: `[x]` implemented and verified · `[~]` partially implemented within MVP constraints ·
`[ ]` deferred / not in MVP.

---

## Phase 0 — Scope and source-data profiling

| Item | Status | Notes |
|---|---|---|
| Five-component boundary enforced | `[x]` | No MineLocal/BorderFlow/Tourism/Energy code or UI |
| At least three usable datasets documented | `[x]` | Five synthetic demo datasets (rainfall, production, prices, demand, availability) |
| Source rights/freshness recorded | `[x]` | Source registry has owner, classification, synthetic flag; freshness computed |
| Canonical geography/commodity/indicator/unit definitions | `[x]` | Seeded reference catalogue |
| Data-quality rules | `[x]` | Required columns, types, ranges, codes, dates, units, currency, duplicates |
| Forecast targets | `[x]` | Production (FarmChain) and market price (MarketPulse) |
| Access limitations recorded | `[x]` | Demo disclaimer shown in UI and API responses |

Exit gate achieved for the prototype: a signed-off data catalogue is represented in the dataset
registry and canonical reference data.

---

## Phase 1 — Technical foundation

| Item | Status | Notes |
|---|---|---|
| Repository/module structure | `[x]` | FastAPI modular monolith; React/Vite frontend |
| React shell + routing | `[x]` | Auth-guarded layout, seven views |
| FastAPI module structure | `[x]` | identity, governance, farmchain, marketpulse, ere, forecasting, dashboard |
| PostgreSQL | `[~]` | `PostgresStore` + `db/migrations/0001_init.sql` implemented for Supabase; JSON store remains the default. Live verification and production hardening pending (`docs/SUPABASE_SETUP.md`) |
| Authentication + RBAC | `[x]` | JWT (HS256) + role checks on every protected route; demo accounts |
| Audit baseline | `[x]` | Append-only audit events; admin/auditor read endpoint |
| Automated build/test | `[x]` | 32 backend tests; frontend `tsc` + Vite production build |

Exit gate: authenticated users reach role-scoped views; build/test path works.

---

## Phase 2 — Integration and governance (built before dashboard content)

| Item | Status | Notes |
|---|---|---|
| Source/dataset registry | `[x]` | Registration endpoints and UI |
| Ingestion job model | `[x]` | Immutable batch id, counts, timestamps, submitter, raw path, content hash |
| CSV adapter | `[x]` | Encoding fallback, header normalisation, 10 MB limit |
| Raw batch retention | `[x]` | File stored under `ZEIN_DATA_DIR/raw`; never overwritten |
| Schema validation | `[x]` | Dataset-level required-column failure path |
| Row validation + quarantine | `[x]` | Reason-coded quality issues; raw row retained |
| Canonical standardisation | `[x]` | Indicators, units, geographies, commodities, markets, periods |
| Dataset versioning | `[x]` | New version per accepted batch |
| Duplicate detection | `[x]` | Natural-key dedupe across batches |
| Quality issue workflow | `[x]` | Severity, status, message, row, dataset, job |
| Freshness + lineage queries | `[x]` | Freshness endpoint; observation lineage endpoint |
| Scheduled orchestration (Airflow) | `[ ]` | Not required to demonstrate the MVP; manual/controlled batch ingestion implemented |

Exit gate: three+ datasets ingest repeatably with traceable accepted/rejected records — achieved
with five datasets and 8,372 curated observations.

---

## Phase 3 — FarmChain and MarketPulse

| Item | Status | Notes |
|---|---|---|
| FarmChain filters and summaries | `[x]` | Commodity, district, value state |
| Production/area/yield | `[x]` | Yield derived and disclosed |
| Weather series | `[x]` | Rainfall and temperature with source/period |
| Storage | `[~]` | Explicit "not available" state (no permitted storage dataset) |
| Demand | `[x]` | Estimated status preserved |
| Food-security signals | `[x]` | Component signals only; **no composite index** (ADR-11) |
| Surplus/deficit | `[x]` | Rolling 12-month formula, inputs, suppression when missing |
| Distribution recommendations | `[x]` | Options with shared surplus pool, assumptions, missing constraints, human review |
| Market price/availability/demand | `[x]` | Units/currency preserved |
| Comparison + normalisation guard | `[x]` | No implicit conversion |
| Market-gap signals | `[x]` | Inputs exposed; no profitability claim |
| Domain tests | `[x]` | Phase 2/3 test modules |

Exit gate: users inspect source-backed agriculture and market information through secured APIs.

---

## Phase 4 — ERE and Forecasting Engine

| Item | Status | Notes |
|---|---|---|
| Versioned relationship catalogue | `[x]` | Four definitions incl. one hypothesis |
| Evidence, direction, lag, applicability | `[x]` | Explicit per definition |
| Confounders/limitations/validation state | `[x]` | Exposed in API and UI |
| Impact evaluation | `[x]` | Lag-aligned association per district + pooled |
| No causation claims | `[x]` | Enforced in language, response flag and UI banner |
| Hypothesis handling | `[x]` | Food-security link marked `not_evaluated` |
| Baseline models | `[x]` | Naive, moving average, linear trend |
| Time-aware backtesting | `[x]` | Tail holdout; no random split |
| Baseline comparison | `[x]` | Complexity only accepted if it beats naive |
| Model versioning | `[x]` | Version, parameters, code reference |
| Forecast run metadata | `[x]` | Data cutoff, input-series hash, selection reason |
| Uncertainty | `[x]` | Residual-based interval, not a confidence score |
| Insufficient-data gating | `[x]` | Run recorded as withheld; no misleading forecast |
| Domain tests | `[x]` | Phase 4/5 test modules |

Exit gate: a demonstrable ERE chain and evaluated forecasts pass review — achieved (chain index
~0.5; production and price forecasts with backtest metrics).

---

## Phase 5 — Government Dashboard

| Item | Status | Notes |
|---|---|---|
| Overview | `[x]` | KPI cards, freshness, map, trends, relationship/forecast/alert panels |
| FarmChain page | `[x]` | Production, weather, food risk, balance, options, storage state |
| MarketPulse page | `[x]` | Prices, comparison, availability/demand, gaps, forecast |
| ERE view | `[x]` | Chain, link detail, district table, evidence, catalogue |
| Forecast view | `[x]` | Run list, detail chart, metrics, backtest, reproducibility, run form |
| Alerts & reports | `[x]` | Alerts, exportable report, audit trail (role-scoped) |
| Data integration view | `[x]` | Registry, upload, jobs, quality, freshness, lineage, schema contracts |
| Role-based visibility | `[x]` | Server-side RBAC + UI affordances |
| Global filters | `[~]` | Commodity/district/market per view; global scope clearly labelled |
| No business logic in dashboard | `[x]` | Frontend only composes API output; dashboard API composes domain services |

Exit gate: dashboard workflows pass product-owner review (human review pending).

---

## Phase 6 — Hardening and pilot release

| Item | Status | Notes |
|---|---|---|
| Automated unit/integration tests | `[x]` | 32 passing |
| Security/access review | `[~]` | RBAC, JWT, deny-by-default, audit; formal review outstanding |
| Backup/restore | `[ ]` | Belongs to database workstream / pilot infrastructure |
| Operational runbook | `[~]` | README + Docker + configuration |
| User guidance | `[x]` | README + demo script |
| Pilot deployment | `[ ]` | Competition prototype only |

---

## Acceptance-criteria trace (architecture §17)

- **Platform:** AC-PL-01/02/03/04/05 → auth, server-side RBAC, controlled 401/403, audit, provenance
  on displayed indicators. Implemented.
- **Data:** AC-DATA-01/02/03/04/05/06 → five datasets, full batch metadata, quarantine with reason
  codes, lineage preserved, dedupe, freshness. Implemented.
- **FarmChain:** AC-FC-01/02/03/04/05 → inputs, distinct states, resolution, forecast linkage,
  disclosed balance/options. Implemented.
- **MarketPulse:** AC-MP-01/02/03/04/05 → preserved price fields, normalisation guard,
  measurement status, forecast metadata, cadence/last update. Implemented.
- **ERE/Forecast:** AC-ERE-01/02/03, AC-FCST-01/02/03/04 → catalogue, evidence, no causation,
  reproducibility, time-aware baseline, defined uncertainty, withheld insufficient runs. Implemented.
- **Dashboard/Release:** AC-UI-01/02/03/04, AC-REL-01 → navigation, filters, units/freshness/caveats,
  explicit empty/stale/error states, automated tests. Implemented. AC-REL-02/03/04 require the pilot
  environment, security sign-off and Product Owner approval.

---

## Deferred by design

- MineLocal, BorderFlow, Tourism, Energy and all additional sector engines.
- Streaming/real-time ingestion.
- National Food Security Index composite score.
- District downscaling beyond source coverage.
- Autonomous recommendations or operational directives.
- Production-grade PostgreSQL hardening (least-privilege roles/RLS, backup/restore, query-plan review).
