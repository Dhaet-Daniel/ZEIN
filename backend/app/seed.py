"""Seed reference data, demo users, governance registry, ERE catalogue and models.

All business/demo datasets are synthetic. Institutional names are used only to
show the intended integration shape; no data-sharing agreement is implied.
"""

from __future__ import annotations

from app.security import hash_password
from app.store import Store
from app.utils import utc_now

DISCLAIMER = (
    "Synthetic demonstration data for the ZEIN MVP. Not official statistics and "
    "no institutional data-sharing agreement is implied."
)


PROVINCES = [
    ("ZM-CENTRAL", "Central", -14.0, 27.0),
    ("ZM-COPPERBELT", "Copperbelt", -12.9, 27.8),
    ("ZM-EASTERN", "Eastern", -13.6, 32.6),
    ("ZM-LUAPULA", "Luapula", -11.2, 28.9),
    ("ZM-LUSAKA", "Lusaka", -15.4, 28.3),
    ("ZM-MUCHINGA", "Muchinga", -10.5, 32.0),
    ("ZM-NORTHERN", "Northern", -10.2, 31.2),
    ("ZM-NORTHWESTERN", "North-Western", -12.2, 26.4),
    ("ZM-SOUTHERN", "Southern", -16.8, 26.9),
    ("ZM-WESTERN", "Western", -15.2, 23.1),
]

DISTRICTS = [
    ("ZM-LUSAKA-LUSAKA", "Lusaka", "ZM-LUSAKA", -15.4167, 28.2833),
    ("ZM-LUSAKA-CHONGWE", "Chongwe", "ZM-LUSAKA", -15.3167, 28.6833),
    ("ZM-CENTRAL-KABWE", "Kabwe", "ZM-CENTRAL", -14.4469, 28.4464),
    ("ZM-EASTERN-CHIPATA", "Chipata", "ZM-EASTERN", -13.6333, 32.6500),
    ("ZM-SOUTHERN-CHOMA", "Choma", "ZM-SOUTHERN", -16.8000, 26.9833),
    ("ZM-SOUTHERN-LIVINGSTONE", "Livingstone", "ZM-SOUTHERN", -17.8500, 25.8500),
    ("ZM-COPPERBELT-NDOLA", "Ndola", "ZM-COPPERBELT", -12.9667, 28.6333),
    ("ZM-COPPERBELT-KITWE", "Kitwe", "ZM-COPPERBELT", -12.8167, 28.2000),
    ("ZM-NORTHERN-KASAMA", "Kasama", "ZM-NORTHERN", -10.2000, 31.1833),
    ("ZM-WESTERN-MONGU", "Mongu", "ZM-WESTERN", -15.2500, 23.1333),
]

COMMODITIES = [
    ("MAIZE", "Maize", "cereal"),
    ("GROUNDNUT", "Groundnut", "legume"),
    ("SOYA", "Soya", "oilseed"),
    ("RICE", "Rice", "cereal"),
    ("WHEAT", "Wheat", "cereal"),
    ("CASSAVA", "Cassava", "root"),
    ("BEANS", "Beans", "legume"),
]

MARKETS = [
    ("MKT-LUSAKA-CITY", "Lusaka City Market", "ZM-LUSAKA-LUSAKA"),
    ("MKT-SOWETO", "Soweto Market", "ZM-LUSAKA-LUSAKA"),
    ("MKT-KITWE", "Kitwe Central Market", "ZM-COPPERBELT-KITWE"),
    ("MKT-NDOLA", "Ndola Market", "ZM-COPPERBELT-NDOLA"),
    ("MKT-CHIPATA", "Chipata Market", "ZM-EASTERN-CHIPATA"),
    ("MKT-LIVINGSTONE", "Livingstone Market", "ZM-SOUTHERN-LIVINGSTONE"),
    ("MKT-KABWE", "Kabwe Market", "ZM-CENTRAL-KABWE"),
]

UNITS = [
    ("MM", "millimetre", "RAINFALL_MM", "1 mm"),
    ("C", "degree Celsius", "TEMPERATURE_C", "1 C"),
    ("TONNE", "metric tonne", "PRODUCTION_TONNES", "1 tonne = 1000 kg"),
    ("HA", "hectare", "AREA_HA", "1 ha = 10,000 m2"),
    ("T_HA", "tonne per hectare", "YIELD_T_HA", "derived: tonnes / hectares"),
    ("ZMW_KG", "Zambian Kwacha per kilogram", "MARKET_PRICE", "ZMW / kg"),
    ("PCT", "percent", "INFLATION_PCT", "percent"),
]

INDICATORS = [
    ("RAINFALL_MM", "Rainfall", "farmchain", "MM", "Monthly rainfall observation"),
    ("TEMPERATURE_C", "Temperature", "farmchain", "C", "Monthly mean temperature"),
    (
        "PRODUCTION_TONNES",
        "Crop production",
        "farmchain",
        "TONNE",
        "Crop output volume",
    ),
    ("AREA_HA", "Planted area", "farmchain", "HA", "Area under the crop"),
    ("YIELD_T_HA", "Yield", "farmchain", "T_HA", "Derived production per hectare"),
    (
        "DEMAND_TONNES",
        "Commodity demand",
        "farmchain",
        "TONNE",
        "Consumer/processor demand estimate",
    ),
    (
        "AVAILABILITY_TONNES",
        "Commodity availability",
        "marketpulse",
        "TONNE",
        "Market availability/stock observation",
    ),
    (
        "MARKET_PRICE",
        "Market price",
        "marketpulse",
        "ZMW_KG",
        "Retail market price observation",
    ),
    (
        "INFLATION_PCT",
        "Inflation",
        "marketpulse",
        "PCT",
        "Official inflation indicator (not in demo data)",
    ),
]


USERS = [
    (
        "USR-ADMIN",
        "admin@zein.gov.zm",
        "Admin123!",
        "admin",
        "ZEIN Platform Administrator",
        "ORG-ZEIN",
    ),
    (
        "USR-STEWARD",
        "steward@agriculture.gov.zm",
        "Steward123!",
        "steward",
        "Agriculture Data Steward",
        "ORG-MOA",
    ),
    (
        "USR-CONTRIB",
        "contributor@agriculture.gov.zm",
        "Contributor123!",
        "contributor",
        "Agriculture Data Contributor",
        "ORG-MOA",
    ),
    (
        "USR-ANALYST",
        "analyst@zein.gov.zm",
        "Analyst123!",
        "analyst",
        "Government Economic Analyst",
        "ORG-ZEIN",
    ),
    (
        "USR-DECISION",
        "decision@zein.gov.zm",
        "Decision123!",
        "decision_maker",
        "Government Decision Maker",
        "ORG-ZEIN",
    ),
    (
        "USR-MODEL",
        "modeler@zein.gov.zm",
        "Model123!",
        "model_analyst",
        "Forecasting Model Analyst",
        "ORG-ZEIN",
    ),
    (
        "USR-AUDITOR",
        "auditor@zein.gov.zm",
        "Auditor123!",
        "auditor",
        "Independent Auditor",
        "ORG-ZEIN",
    ),
]


DATA_SOURCES = [
    {
        "id": "SRC-ZMD",
        "name": "Rainfall & Temperature (demo feed)",
        "provider": "Zambia Meteorological Department (demonstration stand-in)",
        "organization_code": "ORG-ZMD",
        "source_type": "institutional_demo",
        "contact": "data@zmd.demo",
        "status": "active",
        "notes": DISCLAIMER,
        "is_synthetic": True,
    },
    {
        "id": "SRC-MOA",
        "name": "Crop Production (demo feed)",
        "provider": "Ministry of Agriculture (demonstration stand-in)",
        "organization_code": "ORG-MOA",
        "source_type": "institutional_demo",
        "contact": "data@moa.demo",
        "status": "active",
        "notes": DISCLAIMER,
        "is_synthetic": True,
    },
    {
        "id": "SRC-MOA-DEMAND",
        "name": "Consumer Demand (demo feed)",
        "provider": "Ministry of Agriculture (demonstration stand-in)",
        "organization_code": "ORG-MOA",
        "source_type": "institutional_demo",
        "contact": "data@moa.demo",
        "status": "active",
        "notes": DISCLAIMER,
        "is_synthetic": True,
    },
    {
        "id": "SRC-MKT",
        "name": "Market Prices (demo feed)",
        "provider": "ZEIN Demo Market Feed",
        "organization_code": "ORG-MKT",
        "source_type": "demo",
        "contact": "markets@zein.demo",
        "status": "active",
        "notes": DISCLAIMER,
        "is_synthetic": True,
    },
    {
        "id": "SRC-MKT-AVAIL",
        "name": "Market Availability (demo feed)",
        "provider": "ZEIN Demo Market Feed",
        "organization_code": "ORG-MKT",
        "source_type": "demo",
        "contact": "markets@zein.demo",
        "status": "active",
        "notes": DISCLAIMER,
        "is_synthetic": True,
    },
]


DATASETS = [
    {
        "id": "DSET-RAINFALL",
        "name": "Monthly rainfall by district",
        "description": "Monthly rainfall and mean temperature observations per district.",
        "source_id": "SRC-ZMD",
        "domain": "farmchain",
        "schema_type": "rainfall",
        "indicator_codes": ["RAINFALL_MM", "TEMPERATURE_C"],
        "classification": "internal",
        "refresh_cadence": "monthly",
        "cadence_days": 30,
        "sample_file": "rainfall_monthly.csv",
    },
    {
        "id": "DSET-PRODUCTION",
        "name": "Monthly crop production by district",
        "description": "Crop output, planted area and season by district. Actual and projected states.",
        "source_id": "SRC-MOA",
        "domain": "farmchain",
        "schema_type": "production",
        "indicator_codes": ["PRODUCTION_TONNES", "AREA_HA", "YIELD_T_HA"],
        "classification": "internal",
        "refresh_cadence": "monthly",
        "cadence_days": 30,
        "sample_file": "production_monthly.csv",
    },
    {
        "id": "DSET-MARKET-PRICES",
        "name": "Retail market prices",
        "description": "Commodity retail prices by market with unit and currency.",
        "source_id": "SRC-MKT",
        "domain": "marketpulse",
        "schema_type": "market_prices",
        "indicator_codes": ["MARKET_PRICE"],
        "classification": "internal",
        "refresh_cadence": "monthly",
        "cadence_days": 30,
        "sample_file": "market_prices.csv",
    },
    {
        "id": "DSET-DEMAND",
        "name": "Consumer demand estimates",
        "description": "Estimated consumer demand by district and commodity.",
        "source_id": "SRC-MOA-DEMAND",
        "domain": "farmchain",
        "schema_type": "demand",
        "indicator_codes": ["DEMAND_TONNES"],
        "classification": "internal",
        "refresh_cadence": "monthly",
        "cadence_days": 30,
        "sample_file": "demand_monthly.csv",
    },
    {
        "id": "DSET-AVAILABILITY",
        "name": "Market commodity availability",
        "description": "Commodity availability at market level by month.",
        "source_id": "SRC-MKT-AVAIL",
        "domain": "marketpulse",
        "schema_type": "availability",
        "indicator_codes": ["AVAILABILITY_TONNES"],
        "classification": "internal",
        "refresh_cadence": "monthly",
        "cadence_days": 30,
        "sample_file": "availability_monthly.csv",
    },
]


# Demo datasets are intentionally shared with the platform office so the
# competition demonstration keeps working, while the scope engine still
# demonstrates ownership and restricted-data control.
for _dataset in DATASETS:
    _dataset.setdefault("access_level", "shared")
    _dataset.setdefault("shared_with_orgs", ["ORG-ZEIN"])


RELATIONSHIP_EVIDENCE = [
    {
        "id": "EVD-FC-01",
        "title": "Agronomic rainfall-production dependency",
        "evidence_type": "domain_review_placeholder",
        "reference": "Replace with approved agronomic research before publication.",
        "sample_period": "2023-01/2026-10 (demo series)",
        "method": "Lagged statistical association on synthetic series",
        "strength": "provisional",
        "reviewer": "Unassigned",
        "validation_state": "provisional",
        "notes": "Statistical association only. Does not establish causation.",
    },
    {
        "id": "EVD-MP-01",
        "title": "Supply-availability to price relationship",
        "evidence_type": "economic_theory",
        "reference": "Standard supply/demand reasoning; domain reviewer required.",
        "sample_period": "2023-01/2026-10 (demo series)",
        "method": "Lagged statistical association on synthetic series",
        "strength": "provisional",
        "reviewer": "Unassigned",
        "validation_state": "provisional",
        "notes": "Association may be confounded by inflation, fuel and trade factors.",
    },
    {
        "id": "EVD-MP-02",
        "title": "Price pressure and food-security risk (hypothesis)",
        "evidence_type": "hypothesis",
        "reference": "Not yet evidenced; requires approved methodology.",
        "sample_period": "n/a",
        "method": "Not evaluated",
        "strength": "hypothesis",
        "reviewer": "Unassigned",
        "validation_state": "hypothesis",
        "notes": "Do not present as a validated causal link.",
    },
]


RELATIONSHIP_DEFINITIONS = [
    {
        "id": "REL-FC-01",
        "code": "REL-FC-01",
        "name": "Rainfall -> crop production",
        "source_indicator_code": "RAINFALL_MM",
        "target_indicator_code": "PRODUCTION_TONNES",
        "relationship_type": "dependency",
        "direction": "positive",
        "lag_months": 3,
        "applicability": {
            "commodity": "MAIZE",
            "geography": "national",
            "season": "all",
        },
        "evidence_ids": ["EVD-FC-01"],
        "confounders": [
            "Irrigation",
            "Fertiliser use",
            "Pests and disease",
            "Planting-date choices",
        ],
        "limitations": "Statistical association on a synthetic series; no causal identification.",
        "validation_state": "provisional",
        "version": "1.0.0",
        "reviewer": "Unassigned",
        "effective_from": "2026-01-01",
        "created_at": utc_now(),
    },
    {
        "id": "REL-FC-02",
        "code": "REL-FC-02",
        "name": "Production -> market availability",
        "source_indicator_code": "PRODUCTION_TONNES",
        "target_indicator_code": "AVAILABILITY_TONNES",
        "relationship_type": "supply_demand_link",
        "direction": "positive",
        "lag_months": 1,
        "applicability": {
            "commodity": "MAIZE",
            "geography": "national",
            "season": "all",
        },
        "evidence_ids": ["EVD-MP-01"],
        "confounders": ["Stocks", "Imports", "Post-harvest losses"],
        "limitations": "Availability is a market-level measure aggregated to district; supply chain effects not modelled.",
        "validation_state": "provisional",
        "version": "1.0.0",
        "reviewer": "Unassigned",
        "effective_from": "2026-01-01",
        "created_at": utc_now(),
    },
    {
        "id": "REL-MP-01",
        "code": "REL-MP-01",
        "name": "Market availability -> price",
        "source_indicator_code": "AVAILABILITY_TONNES",
        "target_indicator_code": "MARKET_PRICE",
        "relationship_type": "supply_demand_link",
        "direction": "negative",
        "lag_months": 1,
        "applicability": {
            "commodity": "MAIZE",
            "geography": "national",
            "season": "all",
        },
        "evidence_ids": ["EVD-MP-01"],
        "confounders": ["Inflation", "Fuel prices", "Exchange rate", "Trade policy"],
        "limitations": "Price is averaged across markets; local market segmentation not modelled.",
        "validation_state": "provisional",
        "version": "1.0.0",
        "reviewer": "Unassigned",
        "effective_from": "2026-01-01",
        "created_at": utc_now(),
    },
    {
        "id": "REL-MP-02",
        "code": "REL-MP-02",
        "name": "Price pressure -> food-security risk (hypothesis)",
        "source_indicator_code": "MARKET_PRICE",
        "target_indicator_code": "FOOD_SECURITY_RISK",
        "relationship_type": "influence_hypothesis",
        "direction": "positive",
        "lag_months": 1,
        "applicability": {
            "commodity": "MAIZE",
            "geography": "national",
            "season": "all",
        },
        "evidence_ids": ["EVD-MP-02"],
        "confounders": ["Household income", "Substitution", "Social protection"],
        "limitations": "No approved food-security risk series exists yet; not evaluated.",
        "validation_state": "hypothesis",
        "version": "0.1.0",
        "reviewer": "Unassigned",
        "effective_from": "2026-01-01",
        "created_at": utc_now(),
    },
]


MODEL_DEFINITIONS = [
    {
        "id": "MDEF-PROD",
        "code": "MDEF-PROD",
        "name": "Crop production baseline",
        "domain": "farmchain",
        "target_indicator_code": "PRODUCTION_TONNES",
        "model_family": "baseline",
        "owner": "Model/Data Analyst",
        "intended_use": "Demonstration forecasting of monthly crop output",
        "approval_status": "approved_for_demo",
    },
    {
        "id": "MDEF-PRICE",
        "code": "MDEF-PRICE",
        "name": "Commodity price baseline",
        "domain": "marketpulse",
        "target_indicator_code": "MARKET_PRICE",
        "model_family": "baseline",
        "owner": "Model/Data Analyst",
        "intended_use": "Demonstration forecasting of average market price",
        "approval_status": "approved_for_demo",
    },
]

MODEL_VERSIONS = []
for prefix, target in (("PROD", "PRODUCTION_TONNES"), ("PRICE", "MARKET_PRICE")):
    for family, params in (
        ("naive", {"strategy": "last_value"}),
        ("moving_average", {"strategy": "moving_average", "window": 3}),
        ("linear_trend", {"strategy": "linear_trend"}),
    ):
        MODEL_VERSIONS.append(
            {
                "id": f"MV-{prefix}-{family.upper().replace('_', '')}-1.0",
                "model_definition_id": f"MDEF-{prefix}",
                "version": "1.0.0",
                "family": family,
                "parameters": params,
                "training_period": "auto (pre-cutoff observations)",
                "code_reference": "app/analytics/forecasting.py",
                "approval_status": "approved_for_demo",
                "reproducibility": "Parameters + input series hash stored on every run",
                "created_at": utc_now(),
            }
        )


def _bootstrap(store: Store) -> None:
    now = utc_now()
    organizations = [
        ("ORG-ZEIN", "ZEIN Platform Office", "platform"),
        ("ORG-MOA", "Ministry of Agriculture (demo source)", "government"),
        ("ORG-ZMD", "Zambia Meteorological Department (demo source)", "government"),
        ("ORG-ZAMSTATS", "Zambia Statistics Agency", "government"),
        ("ORG-MKT", "ZEIN Demo Market Feed", "demo"),
    ]
    for code, name, org_type in organizations:
        store.insert(
            "organizations",
            {
                "id": code,
                "code": code,
                "name": name,
                "type": org_type,
                "status": "active",
                "created_at": now,
            },
        )

    for user_id, email, password, role, display_name, org in USERS:
        store.insert(
            "users",
            {
                "id": user_id,
                "email": email,
                "display_name": display_name,
                "role": role,
                "organization_code": org,
                "status": "active",
                "password_hash": hash_password(password),
                "created_at": now,
            },
        )

    store.insert(
        "geographies",
        {
            "id": "ZM",
            "code": "ZM",
            "name": "Zambia",
            "level": "country",
            "parent_code": None,
            "latitude": -13.1339,
            "longitude": 27.8493,
        },
    )
    for code, name, lat, lon in PROVINCES:
        store.insert(
            "geographies",
            {
                "id": code,
                "code": code,
                "name": name,
                "level": "province",
                "parent_code": "ZM",
                "latitude": lat,
                "longitude": lon,
            },
        )
    for code, name, parent, lat, lon in DISTRICTS:
        store.insert(
            "geographies",
            {
                "id": code,
                "code": code,
                "name": name,
                "level": "district",
                "parent_code": parent,
                "latitude": lat,
                "longitude": lon,
            },
        )

    for code, name, category in COMMODITIES:
        store.insert(
            "commodities",
            {"id": code, "code": code, "name": name, "category": category},
        )

    for code, name, district in MARKETS:
        store.insert(
            "markets",
            {"id": code, "code": code, "name": name, "geography_id": district},
        )

    for code, name, indicator, conversion in UNITS:
        store.insert(
            "units",
            {
                "id": code,
                "code": code,
                "name": name,
                "indicator_code": indicator,
                "conversion": conversion,
            },
        )

    for code, name, domain, unit, description in INDICATORS:
        store.insert(
            "indicators",
            {
                "id": code,
                "code": code,
                "name": name,
                "domain": domain,
                "unit_code": unit,
                "description": description,
            },
        )

    for source in DATA_SOURCES:
        store.insert(
            "data_sources",
            {
                **source,
                "classification": "internal",
                "created_at": now,
                "created_by": "system:seed",
            },
        )

    for dataset in DATASETS:
        source = store.get("data_sources", dataset["source_id"]) or {}
        store.insert(
            "datasets",
            {
                **dataset,
                "owner_organization": source.get("organization_code"),
                "status": "registered",
                "is_synthetic": True,
                "disclaimer": DISCLAIMER,
                "created_at": now,
                "created_by": "system:seed",
                "last_ingested_at": None,
                "last_ingestion_job_id": None,
            },
        )

    for evidence in RELATIONSHIP_EVIDENCE:
        store.insert("relationship_evidence", {**evidence, "created_at": now})

    for relationship in RELATIONSHIP_DEFINITIONS:
        store.insert("relationship_definitions", relationship)

    for definition in MODEL_DEFINITIONS:
        store.insert("model_definitions", {**definition, "created_at": now})

    for version in MODEL_VERSIONS:
        store.insert("model_versions", version)

    store.insert(
        "audit_events",
        {
            "id": "audit_bootstrap",
            "actor": "system:seed",
            "action": "platform.bootstrap",
            "resource_type": "platform",
            "resource_id": None,
            "outcome": "success",
            "metadata": {"disclaimer": DISCLAIMER},
            "created_at": now,
        },
    )


def ensure_access_metadata(store: Store) -> int:
    """Backfill explicit access scope on pre-existing synthetic demo datasets.

    New seeds carry ``access_level``/``shared_with_orgs`` directly; this keeps
    older local stores (created before the scope engine) working without
    weakening restricted institutional data.
    """
    changed = 0
    for dataset in store.all("datasets"):
        if dataset.get("is_synthetic") and not dataset.get("access_level"):
            store.update(
                "datasets",
                dataset["id"],
                {"access_level": "shared", "shared_with_orgs": ["ORG-ZEIN"]},
            )
            changed += 1
    return changed


def seed_if_empty(store: Store) -> bool:
    if store.count("users") > 0:
        return False
    _bootstrap(store)
    return True
