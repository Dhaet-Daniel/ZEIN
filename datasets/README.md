# ZEIN Demo Datasets

> **Synthetic data only.** These files were generated for the competition prototype. They are not
> official Zambian statistics, and no institutional data-sharing agreement is implied.

The generator is deterministic (`SEED = 20261202`) and produces plausible but synthetic series with
the intended associations:

- rainfall at a 3-month lag is positively associated with monthly production;
- market availability at a 1-month lag is negatively associated with price;
- urban districts are net demanders (deficits) while rural districts are net suppliers (surpluses);
- a small number of deliberately invalid rows and one duplicate demonstrate validation/quarantine.

Regenerate:

```powershell
& backend\.venv\Scripts\python.exe datasets\generate_samples.py
```

## Files

### `rainfall_monthly.csv` → `DSET-RAINFALL` (FarmChain)

| Column | Type | Notes |
|---|---|---|
| `district` | text | Must match a registered district |
| `month` | `YYYY-MM` | Observation period |
| `rainfall_mm` | number ≥ 0 | Canonical `RAINFALL_MM` (MM) |
| `temperature_c` | number, optional | Canonical `TEMPERATURE_C` (C) |
| `source_note` | text, optional | Retained in raw lineage |

Maps to indicators: `RAINFALL_MM`, `TEMPERATURE_C`.

### `production_monthly.csv` → `DSET-PRODUCTION` (FarmChain)

| Column | Type | Notes |
|---|---|---|
| `district` | text | |
| `month` | `YYYY-MM` | |
| `crop` | text | `Maize`, `Groundnut`, `Soya` |
| `production_tonnes` | number ≥ 0 | `PRODUCTION_TONNES` |
| `area_ha` | number > 0, optional | `AREA_HA`; yield derived as production/area |
| `season` | text, optional | Derived from month if absent |
| `status_type` | `actual` / `projected` | Preserved; never merged |

Maps to indicators: `PRODUCTION_TONNES`, `AREA_HA`, `YIELD_T_HA` (derived).

### `market_prices.csv` → `DSET-MARKET-PRICES` (MarketPulse)

| Column | Type | Notes |
|---|---|---|
| `market` | text | Must match a registered market |
| `district` | text | Checked against market geography |
| `commodity` | text | |
| `date` | `YYYY-MM-DD` | |
| `price_zmw` | number > 0 | |
| `unit` | `kg` | Mapped to `ZMW_KG`; other units rejected without conversion |
| `currency` | `ZMW` | Other currencies rejected without an exchange rate |
| `price_type` | text, optional | Preserved in attributes |

Maps to indicator: `MARKET_PRICE` (unit `ZMW_KG`).

### `demand_monthly.csv` → `DSET-DEMAND` (FarmChain)

| Column | Type | Notes |
|---|---|---|
| `district` | text | |
| `month` | `YYYY-MM` | |
| `commodity` | text | |
| `demand_tonnes` | number ≥ 0 | |
| `status_type` | typically `estimated` | Measurement/estimation status preserved |

Maps to indicator: `DEMAND_TONNES`.

### `availability_monthly.csv` → `DSET-AVAILABILITY` (MarketPulse)

| Column | Type | Notes |
|---|---|---|
| `market` | text | |
| `district` | text | Checked against market geography |
| `month` | `YYYY-MM` | |
| `commodity` | text | |
| `availability_tonnes` | number ≥ 0 | Market-level, not a national stock figure |

Maps to indicator: `AVAILABILITY_TONNES`.

## Deliberate quality problems

| Dataset | Problem | Expected handling |
|---|---|---|
| Rainfall | district `Atlantis`, month `2025-13`, negative rainfall | Row quarantined (`UNKNOWN_GEOGRAPHY`, `INVALID_PERIOD`, `NEGATIVE_VALUE`) |
| Production | `UNKNOWN_CROP`, negative production | Row quarantined (`UNKNOWN_COMMODITY`, `NEGATIVE_VALUE`) |
| Demand | negative demand | Row quarantined (`NEGATIVE_VALUE`) |
| Market prices | one exact duplicate row | Duplicate skipped (natural key) |
| Market prices | unknown market + invalid date + blank price | Row quarantined (`UNKNOWN_MARKET`, `INVALID_DATE`, `MISSING_VALUE`) |

Expected initial curated total: **8,372 observations** (including derived area and yield).

## Natural keys

- rainfall: district + month
- production: district + month + crop
- market prices: market + commodity + date + unit + currency
- demand: district + month + commodity
- availability: market + month + commodity

The platform's canonical dedupe key is
`indicator_code + geography_id + commodity_id + market_id + observation_period + status_type + unit_code`.
