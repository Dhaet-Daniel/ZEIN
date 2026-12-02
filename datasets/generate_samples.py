"""
Generate the ZEIN MVP demonstration datasets.

These are synthetic, plausible datasets used only to exercise the ZEIN
integration + intelligence pipeline. They are NOT official Zambian statistics.

The data is generated so that:
  - rainfall (t-2) is positively associated with production (t)
  - availability (t-1) is negatively associated with market price (t)
  - a small number of deliberately invalid rows exist to demonstrate
    validation / quarantine / duplicate detection.

Run:
    python datasets/generate_samples.py
"""

from __future__ import annotations

import csv
import math
import random
from pathlib import Path

import numpy as np

SEED = 20261202
random.seed(SEED)
np.random.seed(SEED)

OUT_DIR = Path(__file__).resolve().parent / "sample"
OUT_DIR.mkdir(parents=True, exist_ok=True)

MONTHS = []
for year in range(2023, 2027):
    for month in range(1, 13):
        if year == 2026 and month > 10:
            continue
        MONTHS.append(f"{year}-{month:02d}")

CUTOFF_MONTH = "2026-06"  # observations after this are "projected"

# district -> (province, latitude, longitude, rain_scale, production_base, demand_base)
# Urban districts intentionally consume more than they produce so the demo
# shows both surplus (rural) and deficit (urban) supply-demand signals.
DISTRICTS = {
    "Lusaka": ("Lusaka", -15.4167, 28.2833, 260, 5200, 9000),
    "Chongwe": ("Lusaka", -15.3167, 28.6833, 250, 3100, 1400),
    "Kabwe": ("Central", -14.4469, 28.4464, 270, 3600, 2600),
    "Chipata": ("Eastern", -13.6333, 32.6500, 300, 4100, 2100),
    "Choma": ("Southern", -16.8000, 26.9833, 210, 2800, 1300),
    "Livingstone": ("Southern", -17.8500, 25.8500, 190, 2200, 2200),
    "Ndola": ("Copperbelt", -12.9667, 28.6333, 320, 3800, 6000),
    "Kitwe": ("Copperbelt", -12.8167, 28.2000, 310, 3500, 6500),
    "Kasama": ("Northern", -10.2000, 31.1833, 330, 3000, 1500),
    "Mongu": ("Western", -15.2500, 23.1333, 170, 1800, 1000),
}

COMMODITIES = {
    "Maize": {"factor": 1.00, "price": 8.0},
    "Groundnut": {"factor": 0.32, "price": 21.0},
    "Soya": {"factor": 0.45, "price": 15.0},
}

MARKETS = {
    "Lusaka City Market": ("Lusaka", 0.55),
    "Soweto Market": ("Lusaka", 0.45),
    "Kitwe Central Market": ("Kitwe", 1.00),
    "Ndola Market": ("Ndola", 1.00),
    "Chipata Market": ("Chipata", 1.00),
    "Livingstone Market": ("Livingstone", 1.00),
    "Kabwe Market": ("Kabwe", 1.00),
}

RAINY_PEAK_MONTH = 1


def season_factor(month_str: str) -> float:
    """0..1 seasonal rainfall curve, peaking in January."""
    month_of_year = int(month_str.split("-")[1])
    return 0.5 * (
        1.0 + math.cos(2.0 * math.pi * (month_of_year - RAINY_PEAK_MONTH) / 12.0)
    )


def harvest_factor(month_str: str) -> float:
    """Harvest intensity peaking around June."""
    month_of_year = int(month_str.split("-")[1])
    distance = min(abs(month_of_year - 6), 12 - abs(month_of_year - 6))
    return math.exp(-0.5 * (distance / 2.0) ** 2)


def month_range() -> list[str]:
    return list(MONTHS)


def normalised(values: dict[str, float]) -> dict[str, float]:
    mean = sum(values.values()) / len(values) if values else 0.0
    if mean == 0:
        return {k: 0.0 for k in values}
    return {k: v / mean for k, v in values.items()}


def generate() -> None:
    months = month_range()

    # ---- rainfall -------------------------------------------------------
    rainfall: dict[tuple[str, str], float] = {}
    rainfall_rows = []
    for district, (_, _, _, rain_scale, _, _) in DISTRICTS.items():
        district_values = []
        for month in months:
            seasonal = season_factor(month)
            value = rain_scale * (0.08 + 0.92 * seasonal)
            value += float(np.random.normal(0, max(6.0, value * 0.10)))
            value = max(0.0, value)
            rainfall[(district, month)] = value
            district_values.append(round(value, 1))
            temperature = (
                22.0 + 6.0 * (1.0 - seasonal) + float(np.random.normal(0, 0.8))
            )
            rainfall_rows.append(
                {
                    "district": district,
                    "month": month,
                    "rainfall_mm": round(value, 1),
                    "temperature_c": round(temperature, 1),
                    "source_note": "ZEIN synthetic demo rainfall",
                }
            )
        # store normalised rainfall for later use
    rain_norm = {
        d: normalised({m: rainfall[(d, m)] for m in months}) for d in DISTRICTS
    }

    # ---- production -----------------------------------------------------
    production: dict[tuple[str, str, str], float] = {}
    production_rows = []
    for district, (_, _, _, _, prod_base, _) in DISTRICTS.items():
        for commodity, meta in COMMODITIES.items():
            for month in months:
                lag = 2
                lag_index = months.index(month) - lag
                lag_norm = (
                    rain_norm[district][months[lag_index]] if lag_index >= 0 else 1.0
                )
                h = harvest_factor(month)
                base = prod_base * meta["factor"]
                value = base * (0.45 + 0.85 * lag_norm) * (0.45 + 1.15 * h)
                value += float(np.random.normal(0, max(8.0, value * 0.07)))
                value = max(0.0, value)
                production[(district, commodity, month)] = value
                status = "actual" if month <= CUTOFF_MONTH else "projected"
                # area derived from an assumed yield that itself tracks rainfall
                assumed_yield = 1.6 + 0.9 * lag_norm
                area = value / max(0.5, assumed_yield)
                season = (
                    f"{int(month[:4])}/{int(month[:4]) + 1}"
                    if int(month.split("-")[1]) >= 10
                    else f"{int(month[:4]) - 1}/{int(month[:4])}"
                )
                production_rows.append(
                    {
                        "district": district,
                        "month": month,
                        "crop": commodity,
                        "production_tonnes": round(value, 2),
                        "area_ha": round(area, 2),
                        "season": season,
                        "status_type": status,
                    }
                )

    # ---- demand ---------------------------------------------------------
    demand: dict[tuple[str, str, str], float] = {}
    demand_rows = []
    for district, (_, _, _, _, _, demand_base) in DISTRICTS.items():
        for commodity, meta in COMMODITIES.items():
            for month in months:
                season = season_factor(month)
                value = demand_base * meta["factor"] * (1.0 + 0.12 * season)
                value += float(np.random.normal(0, max(5.0, value * 0.05)))
                value = max(1.0, value)
                demand[(district, commodity, month)] = value
                demand_rows.append(
                    {
                        "district": district,
                        "month": month,
                        "commodity": commodity,
                        "demand_tonnes": round(value, 2),
                        "status_type": "estimated",
                    }
                )

    # ---- availability ---------------------------------------------------
    availability: dict[tuple[str, str, str], float] = {}
    availability_rows = []
    for market, (district, share) in MARKETS.items():
        for commodity in COMMODITIES:
            for month in months:
                p = production.get((district, commodity, month), 0.0)
                d = demand.get((district, commodity, month), 0.0)
                # availability includes a baseline stock buffer so it does not
                # collapse to zero in the dry season (which would create
                # unrealistic price spikes)
                value = max(20.0, (p * 0.60 + d * 0.50 - d * 0.30) * share)
                value += float(np.random.normal(0, max(5.0, value * 0.06)))
                value = max(5.0, value)
                availability[(market, commodity, month)] = value
                availability_rows.append(
                    {
                        "market": market,
                        "district": district,
                        "month": month,
                        "commodity": commodity,
                        "availability_tonnes": round(value, 2),
                    }
                )

    # ---- market prices --------------------------------------------------
    price_rows = []
    for market, (district, share) in MARKETS.items():
        for commodity, meta in COMMODITIES.items():
            series = [availability[(market, commodity, m)] for m in months]
            series_norm = normalised(
                {m: availability[(market, commodity, m)] for m in months}
            )
            for idx, month in enumerate(months):
                year_offset = (int(month[:4]) - 2023) + (
                    int(month.split("-")[1]) - 1
                ) / 12
                inflation = (1.0 + 0.12) ** year_offset
                lag_norm = series_norm[months[idx - 1]] if idx >= 1 else 1.0
                seasonal = 1.0 + 0.10 * (1.0 - season_factor(month))
                value = (
                    meta["price"]
                    * inflation
                    * (1.0 + 0.35 * (1.0 - lag_norm))
                    * seasonal
                )
                value += float(np.random.normal(0, max(0.05, value * 0.035)))
                value = max(0.5, value)
                price_rows.append(
                    {
                        "market": market,
                        "district": district,
                        "commodity": commodity,
                        "date": f"{month}-15",
                        "price_zmw": round(value, 2),
                        "unit": "kg",
                        "currency": "ZMW",
                        "price_type": "retail",
                    }
                )

    # ---- inject deliberate quality problems ----------------------------
    rainfall_rows.append(
        {
            "district": "Atlantis",
            "month": "2025-13",
            "rainfall_mm": -5,
            "temperature_c": 25,
            "source_note": "invalid demo row",
        }
    )
    production_rows.append(
        {
            "district": "Lusaka",
            "month": "2025-06",
            "crop": "UNKNOWN_CROP",
            "production_tonnes": -100,
            "area_ha": 50,
            "season": "2024/2025",
            "status_type": "actual",
        }
    )
    demand_rows.append(
        {
            "district": "Kabwe",
            "month": "2025-06",
            "commodity": "Maize",
            "demand_tonnes": -5,
            "status_type": "estimated",
        }
    )
    # duplicate row for deletion/duplicate detection demonstration
    if price_rows:
        price_rows.append(dict(price_rows[10]))
    price_rows.append(
        {
            "market": "Nowhere Market",
            "district": "Lusaka",
            "commodity": "Maize",
            "date": "not-a-date",
            "price_zmw": "",
            "unit": "kg",
            "currency": "ZMW",
            "price_type": "retail",
        }
    )

    def write(name: str, rows: list[dict]) -> None:
        path = OUT_DIR / name
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"wrote {path.name}: {len(rows)} rows")

    write("rainfall_monthly.csv", rainfall_rows)
    write("production_monthly.csv", production_rows)
    write("demand_monthly.csv", demand_rows)
    write("availability_monthly.csv", availability_rows)
    write("market_prices.csv", price_rows)

    # quick sanity check of the intended associations (national monthly means)
    print("\nAssociation sanity check (pearson r):")
    for lag in (0, 1, 2, 3):
        xs, ys = [], []
        for idx, month in enumerate(months):
            if idx - lag < 0:
                continue
            r = np.mean([rainfall[(d, months[idx - lag])] for d in DISTRICTS])
            p = np.sum([production[(d, "Maize", month)] for d in DISTRICTS])
            xs.append(r)
            ys.append(p)
        print(
            f"  rainfall(t-{lag}) vs maize production(t): r={np.corrcoef(xs, ys)[0, 1]:+.3f}"
        )

    xs, ys = [], []
    for idx, month in enumerate(months):
        if idx < 1:
            continue
        a = np.mean([availability[(m, "Maize", months[idx - 1])] for m in MARKETS])
        pr = np.mean(
            [
                row["price_zmw"]
                for row in price_rows
                if row["commodity"] == "Maize" and row["date"] == f"{month}-15"
            ]
        )
        xs.append(a)
        ys.append(pr)
    print(f"  availability(t-1) vs maize price(t): r={np.corrcoef(xs, ys)[0, 1]:+.3f}")


if __name__ == "__main__":
    generate()
