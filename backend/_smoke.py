import json
import os
import shutil
from pathlib import Path

SMOKE_DIR = Path(__file__).resolve().parent / ".smoke_data"
if SMOKE_DIR.exists():
    shutil.rmtree(SMOKE_DIR)
os.environ["ZEIN_DATA_DIR"] = str(SMOKE_DIR)
os.environ["ZEIN_AUTOLOAD_DEMO"] = "false"

from app.store import Store  # noqa: E402
from app.seed import seed_if_empty  # noqa: E402
from app.demo import ensure_demo  # noqa: E402
from app.modules.farmchain import service as fc  # noqa: E402
from app.modules.marketpulse import service as mp  # noqa: E402
from app.modules.ere import service as ere  # noqa: E402
from app.modules.forecasting import service as fcs  # noqa: E402
from app.modules.dashboard import service as dash  # noqa: E402
from app.modules.governance import service as gov  # noqa: E402

store = Store(SMOKE_DIR / "store.json")
seed_if_empty(store)
print("seeded:", {t: store.count(t) for t in ("users", "datasets", "indicators")})
result = ensure_demo(store)
print("demo:", json.dumps(result["totals"], indent=2))
print("ingested jobs:")
for job in result["ingested"]:
    print("  ", job)

print("\n--- observations by indicator ---")
counts = {}
for obs in store.all("observations"):
    counts[obs["indicator_code"]] = counts.get(obs["indicator_code"], 0) + 1
print(counts)

print("\n--- quality issues ---")
issues = store.all("quality_issues")
print("count:", len(issues))
for issue in issues[:8]:
    print(
        "  ",
        issue["severity"],
        issue["code"],
        issue.get("row_number"),
        issue["message"][:90],
    )

print("\n--- farmchain production ---")
prod = fc.production(store, commodity_id="MAIZE")
print(
    "available:",
    prod["available"],
    "series:",
    len(prod["series"]),
    "totals:",
    prod["totals"],
)

print("\n--- food security ---")
food = fc.food_security(store, "MAIZE")
print(
    "signals:",
    len(food["signals"]),
    "risk levels:",
    [s["risk_level"] for s in food["signals"]],
)

print("\n--- surplus/deficit ---")
bal = fc.surplus_deficit(store, "MAIZE")
print([(r["geography_name"], r["status"], r["balance_tonnes"]) for r in bal["rows"]])

print("\n--- market prices ---")
prices = mp.prices(store, commodity_id="MAIZE")
print(
    "latest:",
    len(prices["latest"]),
    "changes:",
    prices["changes"][:2],
    "comparability:",
    prices["comparability"],
)

print("\n--- opportunities ---")
opps = mp.opportunities(store, "MAIZE")
print(
    [
        (s.get("geography_name"), s["status"], s.get("gap_tonnes"))
        for s in opps["signals"]
    ]
)

print("\n--- ere chain ---")
chain = ere.impacts(store, "MAIZE")
print(chain["summary"])
print(chain["narrative"])
for link in chain["links"]:
    print(
        "  ",
        link.get("code"),
        link.get("evaluation_status"),
        (link.get("summary") or {}).get("weighted_correlation"),
    )

print("\n--- forecasts ---")
for run in fcs.latest_forecasts(store, commodity_id="MAIZE")["runs"]:
    print(
        "  ",
        run["target_indicator_code"],
        run["model_family"],
        run["status"],
        "values:",
        len(run.get("values", [])),
    )
    if run.get("evaluation"):
        print(
            "     metrics:",
            run["evaluation"].get("metrics"),
            "baseline:",
            run["evaluation"].get("baseline_metrics"),
        )

print("\n--- dashboard ---")
overview = dash.overview(store, "MAIZE")
print("kpis:", [(k["key"], k["value"]) for k in overview["executive_indicators"]])
print(
    "map points:",
    len(overview["map"]["points"]),
    "alerts:",
    overview["alerts"]["count"],
)
json.dumps(overview)  # serialization check
print("\nJSON serialization OK")

print("\n--- recommendations ---")
rec = fc.recommendations(store, "MAIZE", actor="smoke")
print("options:", len(rec["options"]))
for opt in rec["options"][:3]:
    print("  ", opt["title"], [a["quantity_tonnes"] for a in opt["proposed_options"]])

print("\n--- freshness ---")
print(gov.dataset_freshness(store))
print("\nSMOKE_OK")
