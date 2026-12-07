"""Government Dashboard REST endpoints (presentation aggregation only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.modules.dashboard import service
from app.security import DASHBOARD_READ, require_roles
from app.scoping import get_scoped_store

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview")
def overview(
    commodity_id: str = Query("MAIZE"),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*DASHBOARD_READ)),
) -> dict:
    return service.overview(store, commodity_id=commodity_id)


@router.get("/freshness")
def freshness(
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*DASHBOARD_READ)),
) -> dict:
    return service.freshness(store)


@router.get("/alerts")
def alerts(
    commodity_id: str = Query("MAIZE"),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*DASHBOARD_READ)),
) -> dict:
    return service.alerts(store, commodity_id=commodity_id)


@router.get("/reports")
def reports(
    commodity_id: str = Query("MAIZE"),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*DASHBOARD_READ)),
) -> dict:
    return service.reports(store, commodity_id=commodity_id)
