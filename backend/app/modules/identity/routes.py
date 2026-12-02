"""Authentication, current-user and canonical reference data endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.schemas import LoginRequest
from app.security import (
    create_access_token,
    get_current_user,
    role_label,
    verify_password,
)
from app.store import Store, get_store
from app.utils import utc_now

router = APIRouter(tags=["identity"])


def _public_user(user: dict) -> dict:
    return {
        "id": user["id"],
        "email": user["email"],
        "display_name": user.get("display_name"),
        "role": user.get("role"),
        "role_label": role_label(user.get("role", "")),
        "organization_code": user.get("organization_code"),
        "status": user.get("status"),
    }


@router.post("/auth/login")
def login(payload: LoginRequest, store: Store = Depends(get_store)) -> dict:
    user = store.find_one("users", email=payload.email.strip().lower())
    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user.get("status") != "active":
        raise HTTPException(status_code=403, detail="Account is not active")
    token = create_access_token(user)
    store.audit(user["email"], "auth.login", "user_account", user["id"], "success")
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _public_user(user),
    }


@router.get("/me")
def me(user: dict = Depends(get_current_user)) -> dict:
    return {
        **_public_user(user),
        "permissions_note": "Read access is additionally constrained by organisation and dataset scope.",
        "as_of": utc_now(),
    }


@router.get("/auth/demo-accounts")
def demo_accounts(store: Store = Depends(get_store)) -> dict:
    accounts = [
        {
            "email": user["email"],
            "display_name": user.get("display_name"),
            "role": user.get("role"),
            "role_label": role_label(user.get("role", "")),
            "organization_code": user.get("organization_code"),
        }
        for user in store.all("users")
    ]
    return {
        "accounts": accounts,
        "note": "Demo accounts only. Passwords are documented in the project README.",
    }


@router.get("/reference/catalogue")
def reference_catalogue(
    store: Store = Depends(get_store), _: dict = Depends(get_current_user)
) -> dict:
    geographies = store.all("geographies")
    return {
        "geographies": geographies,
        "provinces": [g for g in geographies if g.get("level") == "province"],
        "districts": [g for g in geographies if g.get("level") == "district"],
        "commodities": store.all("commodities"),
        "markets": store.all("markets"),
        "indicators": store.all("indicators"),
        "units": store.all("units"),
        "organizations": store.all("organizations"),
    }


@router.get("/reference/geographies")
def geographies(
    store: Store = Depends(get_store), _: dict = Depends(get_current_user)
) -> dict:
    return {"geographies": store.all("geographies")}


@router.get("/reference/commodities")
def commodities(
    store: Store = Depends(get_store), _: dict = Depends(get_current_user)
) -> dict:
    return {"commodities": store.all("commodities")}


@router.get("/reference/indicators")
def indicators(
    store: Store = Depends(get_store), _: dict = Depends(get_current_user)
) -> dict:
    return {"indicators": store.all("indicators"), "units": store.all("units")}


@router.get("/reference/markets")
def markets(
    store: Store = Depends(get_store), _: dict = Depends(get_current_user)
) -> dict:
    return {"markets": store.all("markets")}
