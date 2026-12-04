# ZEIN MVP — Task Breakdown for 5 Developers

This plan assumes five developers and follows the mandatory build order. Phase 1 (integration
foundation) is completed before dashboard content. The physical database is owned by a separate
workstream; Developer 2 owns the repository contract and API surface here and integrates the
PostgreSQL implementation when delivered. **No task in this repo invents the physical schema.**

Status: `[x]` done in this prototype · `[~]` partially done / needs hardening · `[ ]` next.

---

## Team at a glance

| Developer | Primary ownership | Main paths |
|---|---|---|
| **D1 — Data Integration & Validation** | Source/dataset registry, ingestion, validation, standardisation, lineage, quality | `backend/app/modules/governance/`, `backend/app/demo.py`, `datasets/` |
| **D2 — Database Design & APIs** | Repository contract, PostgreSQL integration (external), API contracts, auth integration | `backend/app/store.py`, `backend/app/security.py`, OpenAPI, `docs/DB_INTEGRATION.md` |
| **D3 — FarmChain & MarketPulse** | Domain intelligence and evidence-linked signals | `backend/app/modules/farmchain/`, `backend/app/modules/marketpulse/` |
| **D4 — ERE & Forecasting** | Relationship catalogue/evaluation, baseline forecasting, backtesting | `backend/app/modules/ere/`, `backend/app/modules/forecasting/`, `backend/app/analytics/ere_analysis.py`, `backend/app/analytics/forecasting.py` |
| **D5 — Frontend & Dashboard** | React/TS/Tailwind presentation, dashboard aggregation, roles in UI, reports | `frontend/src/`, `backend/app/modules/dashboard/` |

Cross-cutting: D2 owns CI/containers; D1+D4 own demo data realism; D5 owns accessibility/usability;
all developers own tests for their module.

---

## Working agreements

1. **Contract first.** Domain services read only curated observations. No module reads raw uploads.
2. **Provenance always.** Any new observation field must be traceable to source/dataset/version/job.
3. **No causation language.** ERE output must say "association" unless a causal method and review
   exist. UI must not contradict this.
4. **Distinct value states.** Never merge actual/projected/estimated/forecast values.
5. **Suppress, don't fabricate.** Missing/stale inputs must produce an explicit unavailable state.
6. **Deny by default.** Every new endpoint must declare a role dependency.
7. **Database boundary.** Do not write production SQL/migrations in this repo. Implement/extend the
   `Store` contract and track schema work in `docs/DB_INTEGRATION.md`.
8. **Tests with every endpoint.** Happy path, scope denial, and a missing-data case.

---

## Phase 1 — Integration foundation (must be complete before dashboard work)

### D1 — Data Integration & Validation

| ID | Task | Status | Depends on | Definition of done |
|---|---|---|---|---|
| D1-01 | Source and dataset registration models + endpoints | `[x]` | — | Steward/admin can register; contributor can submit; validation of schema_type |
| D1-02 | CSV upload with raw batch preservation and content hash | `[x]` | D1-01 | File preserved; hash/size/path on job; upload limit enforced |
| D1-03 | Schema-level validation (required columns) | `[x]` | D1-02 | Dataset-level failure path, no partial silent acceptance |
| D1-04 | Row validators for rainfall, production, prices, demand, availability | `[x]` | D1-03 | Reason-coded errors, warnings for outliers/optional fields |
| D1-05 | Standardisation to canonical indicators/units/geos/commodities/markets/periods | `[x]` | D1-04 | Every observation carries transformations; yield derived and disclosed |
| D1-06 | Quarantine + quality-issue records with raw row | `[x]` | D1-04 | Invalid rows do not block valid rows; raw row inspectable |
| D1-07 | Dataset versioning per accepted batch | `[x]` | D1-02 | Version linked to job and observation |
| D1-08 | Natural-key duplicate detection | `[x]` | D1-05 | Re-ingest adds zero observations; duplicate count reported |
| D1-09 | Freshness computation and endpoint | `[x]` | D1-07 | Status current/stale/no_data with cadence |
| D1-10 | Lineage/provenance endpoint + UI data | `[x]` | D1-05 | Observation → raw row + transformations + job/version |
| D1-11 | Idempotent demo loader through the real pipeline | `[x]` | D1-01..10 | Admin can reload; duplicates handled |
| D1-12 | API-detached connector framework (scheduled pull) | `[ ]` | D1-01 | Approved API adapter + retry/rate-limit/logging |
| D1-13 | XLSX adapter + malware/file scanning | `[ ]` | D1-02 | Only if an approved dataset requires it |
| D1-14 | Hardening: encoding edge cases, large-file streaming, row-count limits | `[~]` | D1-02 | Load test with a representative file |

### D2 — Database Design & APIs (contract + external PostgreSQL)

| ID | Task | Status | Depends on | Definition of done |
|---|---|---|---|---|
| D2-01 | Define `Store` repository contract | `[x]` | — | Methods documented; JSON implementation passes tests |
| D2-02 | Canonical observation contract implementation | `[x]` | D1-05 | Fields match architecture §4.3 |
| D2-03 | JWT auth + RBAC dependency groups | `[x]` | — | 401/403 verified; deny by default |
| D2-04 | Audit event helper + read endpoint | `[x]` | D2-03 | Append-only; admin/auditor only |
| D2-05 | OpenAPI contract (FastAPI `/docs`) | `[x]` | all routers | Schemas and error format visible |
| D2-06 | **PostgreSQL repository** implementing `Store` | `[x]` | DB workstream schema | Implemented + verified: 35 tests pass with `ZEIN_STORE=postgres` against a real PostgreSQL instance |
| D2-07 | Migrations strategy (Alembic) | `[~]` | D2-06 | Raw-SQL migration runner implemented; Alembic/rollback deferred |
| D2-08 | Transaction boundaries for ingestion/forecast batches | `[~]` | D2-06 | `bulk_insert` is atomic; ingestion job/version wrapper still to add |
| D2-09 | Index + constraint review per `DB_INTEGRATION.md` | `[~]` | D2-06 | Natural-key uniqueness + indexes implemented; query plans not yet reviewed |
| D2-10 | Object storage for raw files/model artefacts | `[ ]` | D1-02 | Reference stored, not blobs in DB; Supabase Storage integration pending |
| D2-11 | OIDC identity-provider integration | `[ ]` | — | Replace demo accounts; keep role/org claims |
| D2-12 | CI pipeline + container images | `[~]` | — | Dockerfiles present; CI pipeline to be wired |
| D2-13 | Rate limits, upload size limits, request-size guards | `[~]` | D1-02 | Configurable; tested |

### Cross-cutting in Phase 1

| ID | Owner | Task | Status |
|---|---|---|---|
| X-01 | D1 | Synthetic datasets with deliberate invalid/duplicate rows | `[x]` |
| X-02 | D5 | Data Integration page (registry/upload/jobs/quality/freshness/lineage) | `[x]` |
| X-03 | D4 | Demo bootstrap forecasts + ERE evaluation | `[x]` |
| X-04 | D2 | 32-test regression suite | `[x]` |

**Phase 1 exit gate:** five datasets ingest repeatably with traceable accepted/rejected records and
preserved lineage. Achieved.

---

## Phase 2 — FarmChain

### D3 — FarmChain

| ID | Task | Status | Notes |
|---|---|---|---|
| D3-FC-01 | Production/area/yield query + filters | `[x]` | `farmchain/service.py:production` |
| D3-FC-02 | Weather query/freshness | `[x]` | rainfall + temperature |
| D3-FC-03 | Storage unavailable state | `[x]` | explicit suppression |
| D3-FC-04 | Food-security component signals | `[x]` | rolling 12-month coverage + same-month rainfall anomaly |
| D3-FC-05 | Surplus/deficit with disclosed formula | `[x]` | rolling 12-month; inputs + source |
| D3-FC-06 | Distribution options with shared surplus pool | `[x]` | human-review label, constraints missing |
| D3-FC-07 | Forecast reference endpoint | `[x]` | delegates to Forecasting |
| D3-FC-08 | Storage dataset integration (when permitted) | `[ ]` | add indicators + schema when data exists |
| D3-FC-09 | Approved Food Security Index methodology | `[ ]` | blocked on ADR-11 approval |
| D3-FC-10 | Domain edge-case tests (missing demand, single district) | `[~]` | expand |

### D5 — FarmChain UI

| ID | Task | Status | Notes |
|---|---|---|---|
| D5-FC-01 | Filters (commodity/district/state) | `[x]` | |
| D5-FC-02 | Production trend with actual vs projected | `[x]` | |
| D5-FC-03 | Rainfall chart + source/period | `[x]` | |
| D5-FC-04 | Risk-signal cards + component inputs | `[x]` | |
| D5-FC-05 | Balance table with inputs | `[x]` | |
| D5-FC-06 | Recommendation cards + constraints | `[x]` | |
| D5-FC-07 | Empty/stale/insufficient states | `[x]` | |
| D5-FC-08 | Accessibility review (contrast, non-colour cues) | `[x]` | ARIA labels, table scopes, map text alternative |

---

## Phase 3 — MarketPulse

### D3 — MarketPulse

| ID | Task | Status | Notes |
|---|---|---|---|
| D3-MP-01 | Price query with units/currency/date | `[x]` | |
| D3-MP-02 | Trend with defined aggregation | `[x]` | last 3 periods |
| D3-MP-03 | Comparability guard | `[x]` | no implicit conversion |
| D3-MP-04 | Availability + demand | `[x]` | status preserved |
| D3-MP-05 | Market-gap signals | `[x]` | inputs exposed; no profitability |
| D3-MP-06 | Price forecast reference | `[x]` | |
| D3-MP-07 | Inflation indicators (when supplied) | `[ ]` | endpoint reserved |
| D3-MP-08 | Additional commodity grades/price types | `[ ]` | needs source data |
| D3-MP-09 | Domain edge-case tests | `[~]` | multi-unit rejection test |

### D5 — MarketPulse UI

| ID | Task | Status |
|---|---|---|
| D5-MP-01 | Price KPIs, trend, latest table | `[x]` |
| D5-MP-02 | Comparison table + normalisation notice | `[x]` |
| D5-MP-03 | Availability vs demand | `[x]` |
| D5-MP-04 | Gap signals + inputs | `[x]` |
| D5-MP-05 | Forecast reference + caveats | `[x]` |
| D5-MP-06 | Measurement-status labels | `[x]` |

---

## Phase 4 — ERE and Forecasting

### D4 — ERE

| ID | Task | Status | Notes |
|---|---|---|---|
| D4-ERE-01 | Versioned relationship catalogue | `[x]` | four links incl. hypothesis |
| D4-ERE-02 | Evidence records + confounders/limitations | `[x]` | |
| D4-ERE-03 | Lag alignment + per-district association | `[x]` | pooled z-scored |
| D4-ERE-04 | Direction consistency check | `[x]` | |
| D4-ERE-05 | No-causation policy in output + UI | `[x]` | `causation_claim=false`, caveats |
| D4-ERE-06 | Impact chain index + narrative | `[x]` | descriptive only |
| D4-ERE-07 | Reviewer workflow / publish approval | `[ ]` | needs reviewer roles/workflow |
| D4-ERE-08 | Causal methods (only if approved) | `[ ]` | explicitly out of MVP |
| D4-ERE-09 | Persist evaluations (history) | `[x]` | upsert chain evaluation |

### D4 — Forecasting

| ID | Task | Status | Notes |
|---|---|---|---|
| D4-F-01 | Series builder (aggregation rules) | `[x]` | national/geo/commodity |
| D4-F-02 | Naive/MA/trend baselines | `[x]` | |
| D4-F-03 | Time-aware backtest + metrics | `[x]` | MAE/RMSE/MAPE |
| D4-F-04 | Baseline comparison / complexity gate | `[x]` | |
| D4-F-05 | Model versions + parameters | `[x]` | |
| D4-F-06 | Forecast run + values + interval | `[x]` | residual-based |
| D4-F-07 | Input series hash + reproducibility payload | `[x]` | |
| D4-F-08 | Insufficient-data run withholding | `[x]` | |
| D4-F-09 | Drift/error monitoring | `[ ]` | needs new actuals pipeline |
| D4-F-10 | Model approval/rollback workflow | `[ ]` | |
| D4-F-11 | Seasonal/ARIMA/ML candidates | `[ ]` | after data profiling |

### D5 — ERE + Forecast UI

| ID | Task | Status |
|---|---|---|
| D5-ER-01 | Chain visualisation + link selection | `[x]` |
| D5-ER-02 | Evidence/limitations panel | `[x]` |
| D5-ER-03 | Per-district association table | `[x]` |
| D5-ER-04 | Catalogue + validation states | `[x]` |
| D5-ER-05 | No-causation banner | `[x]` |
| D5-F-01 | Model catalogue | `[x]` |
| D5-F-02 | Run list + detail chart + interval lines | `[x]` |
| D5-F-03 | Metrics + baseline comparison | `[x]` |
| D5-F-04 | Backtest actual-vs-predicted | `[x]` |
| D5-F-05 | Reproducibility payload | `[x]` |
| D5-F-06 | Run form (role-gated) | `[x]` |
| D5-F-07 | Withheld-run state | `[x]` |

---

## Phase 5 — Government Dashboard

### D5 — Dashboard

| ID | Task | Status | Notes |
|---|---|---|---|
| D5-DB-01 | App shell, sidebar, auth guard, demo banner | `[x]` | |
| D5-DB-02 | Overview composition endpoint | `[x]` | server-side composition only |
| D5-DB-03 | KPI cards with definitions | `[x]` | labelled demonstration indicators |
| D5-DB-04 | Freshness strip | `[x]` | |
| D5-DB-05 | District map (Leaflet/OSM) | `[x]` | markers, risk colour, resolution note |
| D5-DB-06 | Trends + relationship + forecast + alert panels | `[x]` | |
| D5-DB-07 | Alerts & reports with export | `[x]` | JSON + print |
| D5-DB-08 | Audit trail view (role-scoped) | `[x]` | |
| D5-DB-09 | Global filter scope clarity | `[~]` | per-panel scope labels |
| D5-DB-10 | Usability/UAT with representative users | `[ ]` | pilot activity |
| D5-DB-11 | Responsive/accessibility hardening | `[~]` | ARIA/scopes/text alternatives added; formal a11y audit outstanding |
| D5-DB-12 | Report templates (PDF) | `[ ]` | print-to-PDF works; branded template later |

### D2 — Dashboard APIs and security

| ID | Task | Status |
|---|---|---|
| D2-DB-01 | Dashboard read role group | `[x]` |
| D2-DB-02 | Error format consistency | `[x]` |
| D2-DB-03 | Scope enforcement by organisation/dataset | `[~]` | role-level now; dataset/agreement scope next |
| D2-DB-04 | Load/performance testing | `[ ]` |

---

## Phase 6 — Hardening and pilot

| ID | Owner | Task | Status |
|---|---|---|---|
| H-01 | D2 | PostgreSQL integration + backup/restore test | `[ ]` |
| H-02 | D2 | Security review (JWT, secrets, upload scanning) | `[ ]` |
| H-03 | D2 | CI: lint, type-check, tests, image build | `[ ]` |
| H-04 | D1 | Additional approved datasets and connectors | `[ ]` |
| H-05 | D4 | Model monitoring + retraining triggers | `[ ]` |
| H-06 | D5 | UAT + usability study | `[ ]` |
| H-07 | All | Operational runbook and incident ownership | `[~]` |
| H-08 | All | Product Owner scope + limitations sign-off | `[ ]` |

---

## Suggested sprint slicing

- **Sprint 0 (2 days):** confirm scope, datasets, canonical definitions, roles. (Phase 0)
- **Sprint 1 (1 week):** D1+D2 build registry/ingestion/validation/lineage; D5 shell + login; D3/D4
  stub domain contracts; D5 Data Integration page.
- **Sprint 2 (1 week):** FarmChain + MarketPulse services and views; D4 ERE catalogue; D2 OpenAPI.
- **Sprint 3 (1 week):** ERE evaluation + forecasting engine; forecast UI; dashboard aggregation.
- **Sprint 4 (1 week):** Overview + alerts/reports + audit; hardening; demo script; UAT.
- **Sprint 5 (ongoing):** PostgreSQL integration, security review, pilot deployment (outside MVP).

## Handoff checklist

- [x] Five-component boundary documented and enforced.
- [x] Canonical observation contract and lineage fields.
- [x] Demo datasets and deterministic generator.
- [x] ERE definitions, evidence placeholders and validation states. **Replace placeholders with
      approved evidence and named reviewers before any external claim.**
- [x] Forecast targets, backtesting, metrics and withholding rules.
- [ ] PostgreSQL implementation (external workstream).
- [ ] Formal security/access review.
- [ ] Product Owner approval of scope, known limitations and pilot release.
