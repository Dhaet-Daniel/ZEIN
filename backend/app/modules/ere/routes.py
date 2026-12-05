"""Economic Relationship Engine REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.modules.ere import service
from app.security import READ_INTEL, require_roles
from app.scoping import get_scoped_store

router = APIRouter(prefix="/ere", tags=["economic-relationships"])


@router.get("/relationships")
def relationships(
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.list_relationships(store)


@router.get("/relationships/{relationship_id}")
def relationship(
    relationship_id: str,
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    result = service.get_relationship(store, relationship_id)
    if not result:
        raise HTTPException(status_code=404, detail="Relationship not found")
    return result


@router.get("/impacts")
def impacts(
    commodity_id: str = Query("MAIZE"),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.impacts(store, commodity_id=commodity_id)


@router.get("/evaluations")
def evaluations(
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.recent_impacts(store)
