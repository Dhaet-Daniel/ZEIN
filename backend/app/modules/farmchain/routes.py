"""FarmChain REST endpoints (secured, scoped)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.modules.farmchain import service
from app.security import READ_INTEL, require_roles
from app.scoping import get_scoped_store

router = APIRouter(prefix="/farmchain", tags=["farmchain"])


def _filter_kwargs(
    commodity_id: str | None,
    geography_id: str | None,
    province_code: str | None,
    date_from: str | None,
    date_to: str | None,
    status_type: str | None,
) -> dict:
    return {
        "commodity_id": commodity_id,
        "geography_id": geography_id,
        "province_code": province_code,
        "date_from": date_from,
        "date_to": date_to,
        "status_types": [status_type] if status_type else None,
    }


@router.get("/production")
def production(
    commodity_id: str | None = Query(None),
    geography_id: str | None = Query(None),
    province_code: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    status_type: str | None = Query(None),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.production(
        store,
        **_filter_kwargs(
            commodity_id, geography_id, province_code, date_from, date_to, status_type
        ),
    )


@router.get("/weather")
def weather(
    geography_id: str | None = Query(None),
    province_code: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.weather(
        store,
        geography_id=geography_id,
        province_code=province_code,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/storage")
def storage(
    geography_id: str | None = Query(None),
    province_code: str | None = Query(None),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.storage(
        store, geography_id=geography_id, province_code=province_code
    )


@router.get("/food-security")
def food_security(
    commodity_id: str = Query("MAIZE"),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.food_security(store, commodity_id=commodity_id)


@router.get("/surplus-deficit")
def surplus_deficit(
    commodity_id: str = Query("MAIZE"),
    geography_id: str | None = Query(None),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.surplus_deficit(
        store, commodity_id=commodity_id, geography_id=geography_id
    )


@router.get("/recommendations")
def recommendations(
    commodity_id: str = Query("MAIZE"),
    store = Depends(get_scoped_store),
    user: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.recommendations(
        store, commodity_id=commodity_id, actor=user["email"]
    )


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
