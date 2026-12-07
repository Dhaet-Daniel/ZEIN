"""MarketPulse REST endpoints (secured, scoped)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.modules.marketpulse import service
from app.security import READ_INTEL, require_roles
from app.scoping import get_scoped_store

router = APIRouter(prefix="/marketpulse", tags=["marketpulse"])


def _filter_kwargs(
    commodity_id: str | None,
    market_id: str | None,
    geography_id: str | None,
    date_from: str | None,
    date_to: str | None,
) -> dict:
    return {
        "commodity_id": commodity_id,
        "market_id": market_id,
        "geography_id": geography_id,
        "date_from": date_from,
        "date_to": date_to,
    }


@router.get("/prices")
def prices(
    commodity_id: str | None = Query(None),
    market_id: str | None = Query(None),
    geography_id: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.prices(
        store,
        **_filter_kwargs(commodity_id, market_id, geography_id, date_from, date_to),
    )


@router.get("/comparison")
def comparison(
    commodity_id: str = Query("MAIZE"),
    market_id: list[str] | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.comparison(
        store,
        commodity_id=commodity_id,
        market_ids=market_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/availability")
def availability(
    commodity_id: str | None = Query(None),
    market_id: str | None = Query(None),
    geography_id: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.availability(
        store,
        **_filter_kwargs(commodity_id, market_id, geography_id, date_from, date_to),
    )


@router.get("/demand")
def demand(
    commodity_id: str | None = Query(None),
    geography_id: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.demand(
        store,
        commodity_id=commodity_id,
        geography_id=geography_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/opportunities")
def opportunities(
    commodity_id: str = Query("MAIZE"),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.opportunities(store, commodity_id=commodity_id)


@router.get("/forecasts")
def forecasts(
    commodity_id: str = Query("MAIZE"),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.forecast_refs(store, commodity_id=commodity_id)


@router.get("/summary")
def summary(
    commodity_id: str = Query("MAIZE"),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.summary(store, commodity_id=commodity_id)
