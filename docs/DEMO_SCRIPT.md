# ZEIN MVP — 5-Minute Competition Demo Script

## Pre-flight (before judges arrive)

```powershell
# Terminal 1
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000

# Terminal 2
cd frontend
npm run dev
```

- Open <http://localhost:5173>.
- Confirm the Overview shows KPI cards, a map with 10 district markers, and 2 forecasts.
- Keep two browsers/profiles ready: **Analyst** (exploration) and **Admin** (data integration).
- If the venue has no internet, map tiles will be grey but district markers still render; mention the
  Leaflet/OpenStreetMap dependency.

Demo accounts (also on the login screen): `analyst@zein.gov.zm / Analyst123!`,
`admin@zein.gov.zm / Admin123!`, `modeler@zein.gov.zm / Model123!`.

---

## 0:00–0:40 — Frame the problem (login screen)

Say:

> Zambia's institutions each see part of the economy. Agriculture sees production, weather agencies
> see rainfall, markets see prices — but no one sees how they connect. ZEIN is not a replacement for
> those systems. It is an intelligence layer above them. It integrates fragmented information,
> preserves provenance, and turns relationships into coordinated decision intelligence.

Point to the three principles on the login panel: integration not replacement, evidence and
provenance, human accountability.

Sign in as **Government Analyst**.

## 0:40–1:30 — National Overview (one integrated workflow)

Open **Overview**.

- Point to the **demo data** banner: synthetic data, no institutional agreement implied.
- KPI cards: latest national output, average price, 3-period price change, high-risk districts,
  fresh datasets, open quality issues. Explain these are **demonstration indicators**, not official
  KPIs.
- **Freshness strip**: five sources, each with a status. Stale/missing data would stay visible.
- **Map**: district bubbles coloured by component risk and sized by supply balance. Note the
  resolution warning — no false district precision.
- **Relationship panel**: rainfall → production → availability → price. Read a correlation value and
  immediately add: "association, not causation."
- **Forecast panel**: two versioned forecasts with MAE vs baseline.

Message: "This is the whole mission in one screen — governance, agriculture, markets, relationships
and forecasts."

## 1:30–2:20 — Phase 1: integration and governance (Admin)

Sign out and sign in as **Platform Administrator**. Open **Data Integration**.

- Walk the pipeline strip: register source → upload batch → validate/quarantine → standardise →
  curated observations → lineage.
- Show the **dataset registry**: five datasets, two domains, source ownership, observation counts,
  last ingestion, synthetic flags.
- Click **Load demo datasets**. It re-runs ingestion through the real pipeline. Show that
  re-ingestion reports **duplicates** and adds **zero** new observations — idempotent by natural key.
- Open an **ingestion job**: raw file hash, dataset version, rows received/accepted/rejected/
  duplicated.
- Show **quality issues**: the deliberately invalid rows (unknown district/month, negative value,
  unknown commodity, bad price date) are quarantined with reason codes and the original raw row —
  nothing silently coerced.
- Select a dataset under **Lineage and provenance**: show the transformations and original source row
  for a curated observation.

Message: "Intelligence is only credible if you can trace every number back to a batch."

## 2:20–3:05 — FarmChain and MarketPulse (Analyst)

Sign in as **Analyst**.

**FarmChain**

- Filter commodity Maize; show production trend with **actual vs projected** as separate lines.
- Point to yield being derived and disclosed.
- Food-security panel: component signals only; the **composite index is deliberately not published**
  (ADR-11). Show coverage ratio and rainfall anomaly for a high-risk urban district.
- Supply–demand balance: deficits in urban districts, surpluses in rural districts; formula and
  inputs are shown.
- Distribution options: reallocation proposals with **human review required** and missing
  constraints (logistics, storage, procurement). "ZEIN informs; people decide."

**MarketPulse**

- Prices preserve unit/currency; comparison only where comparable.
- Availability vs demand; potential market-gap signals expose inputs and explicitly do **not** claim
  profitability.

Message: "Same curated observations, two sector lenses."

## 3:05–3:50 — ERE and Forecasting (Analyst → Model Analyst)

**Economic Relationships**

- Show the chain: rainfall (lag 3) → production (lag 1) → availability (lag 1) → price.
- Read the correlations and the chain index. Emphasise the amber integrity banner: correlation is not
  causation; confounders listed; the food-security link remains an unevaluated hypothesis.
- Open a link: evidence, version, reviewer, limitations, per-district associations.

**Forecasts**

- Sign in as **Model Analyst** (or stay signed in if using a model account).
- Show model catalogue (naive, moving average, linear trend) and the baseline rule.
- Select a run: historical vs forecast, interval, model version, data cutoff, input-series hash,
  backtest MAE/RMSE/MAPE vs naive baseline, actual-vs-predicted holdout, limitations.
- Run a new forecast (target, commodity, national, horizon 3). Show the completed run and the
  reproducibility payload.
- Mention withholding: insufficient data never publishes a misleading forecast.

## 3:50–4:30 — Alerts, reports and accountability

**Alerts & Reports**

- Show alerts with severity and evidence.
- Download the report JSON; point out caveats and source dates are preserved.
- As Admin or Auditor, show the **audit trail**: logins, ingestion, demo loads, forecast runs.

## 4:30–5:00 — Close against the definition of success

Tick the criteria verbally:

1. Three+ fragmented datasets uploaded → five, through the pipeline.
2. Validated and standardised → quarantine + canonical observations.
3. Lineage preserved → raw row, transformations, batch hash, version, job.
4. FarmChain intelligence → production/weather/risk/balance/options.
5. MarketPulse intelligence → prices/availability/demand/gaps.
6. ERE discovers and explains relationships → versioned evidence, association only.
7. Forecasting generates future estimates → versioned, backtested, reproducible.
8. Government Dashboard presents one integrated workflow → Overview.

Close:

> ZEIN does not replace Zambia's institutions. It connects what they already know, preserves trust
> through provenance, and gives decision-makers a shared, evidence-based picture — so the country can
> move from reactive to predictive decision-making.

---

## Guardrails for Q&A

- **"Is this real Zambian data?"** No. Synthetic demo data; the architecture's data-sharing and
  governance work is a separate institutional track.
- **"Does this prove rainfall causes price changes?"** No. We show statistical association with
  explicit caveats and confounders; causal claims require approved methods and domain review.
- **"Where is PostgreSQL?"** The database implementation is a separate workstream. This repo defines
  and tests the repository contract, and runs on a JSON store today; `docs/DB_INTEGRATION.md` is the
  handoff spec.
- **"Why no MineLocal/BorderFlow?"** Deliberate MVP scope: five components, Agriculture + Market,
  end-to-end. Other engines are roadmap extension points only.
- **"Is it real-time?"** No. Batch-first; freshness reflects source cadence.
- **"Can it make decisions?"** No. It produces decision support with evidence; authorised humans
  decide.
