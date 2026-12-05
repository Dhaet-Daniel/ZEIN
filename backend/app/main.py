"""ZEIN — Zambia Economic Intelligence Network (MVP backend).

Modular monolith: identity/governance, FarmChain, MarketPulse, ERE,
Forecasting and Dashboard modules share one FastAPI application.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.demo import ensure_demo
from app.errors import register_error_handlers
from app.seed import ensure_access_metadata
from app.modules.dashboard.routes import router as dashboard_router
from app.modules.ere.routes import router as ere_router
from app.modules.farmchain.routes import router as farmchain_router
from app.modules.forecasting.routes import router as forecasting_router
from app.modules.governance.routes import router as governance_router
from app.modules.identity.routes import router as identity_router
from app.modules.marketpulse.routes import router as marketpulse_router
from app.seed import seed_if_empty
from app.store import get_store
from app.utils import utc_now

DISCLAIMER = (
    "ZEIN MVP uses synthetic demonstration data. Figures are not official Zambian "
    "statistics and no institutional data-sharing agreement is implied."
)

app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description=DISCLAIMER,
)

register_error_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API = settings.api_v1_prefix
app.include_router(identity_router, prefix=API)
app.include_router(governance_router, prefix=API)
app.include_router(farmchain_router, prefix=API)
app.include_router(marketpulse_router, prefix=API)
app.include_router(ere_router, prefix=API)
app.include_router(forecasting_router, prefix=API)
app.include_router(dashboard_router, prefix=API)


@app.on_event("startup")
def startup() -> None:
    store = get_store()
    seed_if_empty(store)
    ensure_access_metadata(store)
    if settings.autoload_demo:
        try:
            ensure_demo(store)
        except Exception as exc:  # noqa: BLE001 - never block API startup on demo bootstrap
            store.audit(
                "system:startup",
                "demo.autoload.failed",
                "platform",
                None,
                "failure",
                {"error": str(exc)},
            )


@app.get("/health", tags=["system"])
def health() -> dict:
    return {
        "status": "ok",
        "service": "zein-api",
        "version": settings.version,
        "timestamp": utc_now(),
    }


@app.get("/", tags=["system"])
def root() -> dict:
    return {
        "name": "ZEIN — Zambia Economic Intelligence Network",
        "version": settings.version,
        "docs": "/docs",
        "api_base": API,
        "disclaimer": DISCLAIMER,
    }
