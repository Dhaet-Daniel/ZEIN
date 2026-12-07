"""Authentication and role-based access control.

For the MVP this uses local accounts + signed JWTs. The architecture document
requires OAuth2/OIDC with an institutional provider; the identity provider is
TBD, so the token/role contract here is intentionally compatible with a later
OIDC integration (``sub``, ``role``, ``org`` claims).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
from typing import Iterable

import jwt
from fastapi import Depends, HTTPException, Request, status

from app.config import settings
from app.store import Store, get_store

PBKDF2_ITERATIONS = 200_000

ROLES = {
    "admin": "Platform Administrator",
    "steward": "Institutional Data Steward",
    "contributor": "Institutional Data Contributor",
    "decision_maker": "Government Decision Maker",
    "analyst": "Government Analyst",
    "model_analyst": "Model/Data Analyst",
    "auditor": "Auditor / Read-only Reviewer",
}


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(PBKDF2_ITERATIONS, salt.hex(), digest.hex())


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, AttributeError):
        return False


def create_access_token(user: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "role": user["role"],
        "org": user.get("organization_code"),
        "iat": int(now.timestamp()),
        "exp": int(
            (now + timedelta(minutes=settings.access_token_minutes)).timestamp()
        ),
        "iss": "zein-mvp",
        "aud": "zein-dashboard",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        audience="zein-dashboard",
        issuer="zein-mvp",
    )


def _extract_token(request: Request) -> str | None:
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return None


def get_current_user(request: Request, store: Store = Depends(get_store)) -> dict:
    token = _extract_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = store.get("users", payload.get("sub"))
    if not user or user.get("status") != "active":
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def require_roles(*roles: str):
    allowed = set(roles)

    def dependency(
        request: Request,
        user: dict = Depends(get_current_user),
        store: Store = Depends(get_store),
    ) -> dict:
        if user.get("role") not in allowed:
            store.audit(
                user.get("email", "unknown"),
                "access.role.denied",
                "endpoint",
                None,
                "denied",
                {
                    "role": user.get("role"),
                    "required_roles": sorted(allowed),
                    "method": request.method,
                    "path": request.url.path,
                },
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "FORBIDDEN",
                    "message": "Your role is not permitted to perform this action",
                    "required_roles": sorted(allowed),
                    "role": user.get("role"),
                },
            )
        return user

    return dependency


def is_seed_password_valid(stored: str, candidate: str) -> bool:
    return verify_password(candidate, stored)


# Role groups used by routers (kept here so the permission matrix is explicit)
READ_INTEL = ("admin", "analyst", "decision_maker", "model_analyst", "auditor")
READ_GOVERNANCE = ("admin", "steward", "analyst", "auditor")
WRITE_GOVERNANCE = ("admin", "steward")
SUBMIT_DATA = ("admin", "steward", "contributor")
MODEL_WRITE = ("admin", "model_analyst")
AUDIT_READ = ("admin", "auditor")
DASHBOARD_READ = ("admin", "analyst", "decision_maker", "model_analyst", "auditor")


def _org_code(user: dict | None) -> str | None:
    if not user:
        return None
    org = user.get("organization_code")
    return str(org) if org else None


def can_access_dataset(
    user: dict | None, dataset: dict | None, action: str = "read"
) -> bool:
    """Server-side dataset scope check.

    Access defaults to denied. Platform admin role does NOT bypass
    institution-owned restricted source data. Reads may be allowed through an
    explicit sharing grant; writes/submissions require organisation ownership.
    """
    if not user or not dataset:
        return False
    role = user.get("role")
    org = _org_code(user)
    owner = dataset.get("owner_organization")
    access_level = (
        dataset.get("access_level")
        or ("public" if dataset.get("classification") == "public" else "restricted")
    ).lower()
    shared_with = {str(v) for v in (dataset.get("shared_with_orgs") or []) if v}

    if action in {"read", "export", "derived"}:
        if owner and org == owner:
            return True
        if access_level == "public":
            return True
        if access_level == "shared" and org in shared_with:
            return True
        return False
    if action in {"write", "submit", "manage"}:
        # Writes require ownership, or an explicit sharing grant for a shared
        # (non-restricted) dataset. Restricted datasets never grant admin bypass.
        allowed = bool(owner and org == owner) or (
            access_level == "shared" and org in shared_with
        )
        if not allowed:
            return False
        if action == "submit":
            return role in {"admin", "steward", "contributor"}
        return role in {"admin", "steward"}
    return False


def require_dataset_access(action: str = "read"):
    def dependency(
        dataset_id: str,
        store: Store = Depends(get_store),
        user: dict = Depends(get_current_user),
    ) -> dict:
        dataset = store.get("datasets", dataset_id)
        if not dataset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found"
            )
        if not can_access_dataset(user, dataset, action=action):
            store.audit(
                user.get("email", "unknown"),
                f"dataset.{action}.denied",
                "dataset",
                dataset_id,
                "denied",
                {
                    "user_org": _org_code(user),
                    "dataset_owner": dataset.get("owner_organization"),
                    "role": user.get("role"),
                },
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "DATASET_ACCESS_DENIED",
                    "message": "You do not have access to this dataset",
                },
            )
        return dataset

    return dependency


def accessible_datasets(store: Store, user: dict, action: str = "read") -> list[dict]:
    return [
        d for d in store.all("datasets") if can_access_dataset(user, d, action=action)
    ]


def accessible_dataset_ids(store: Store, user: dict, action: str = "read") -> set[str]:
    return {d["id"] for d in accessible_datasets(store, user, action=action)}


def filter_records_by_dataset(
    records: list[dict], allowed_ids: set[str], dataset_field: str = "dataset_id"
) -> list[dict]:
    return [r for r in records if r.get(dataset_field) in allowed_ids]


def assert_dataset_access(
    store: Store, user: dict, dataset_id: str | None, action: str = "read"
) -> dict:
    dataset = store.get("datasets", dataset_id) if dataset_id else None
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found"
        )
    if not can_access_dataset(user, dataset, action=action):
        store.audit(
            user.get("email", "unknown"),
            f"dataset.{action}.denied",
            "dataset",
            dataset_id,
            "denied",
            {
                "user_org": _org_code(user),
                "dataset_owner": dataset.get("owner_organization"),
                "role": user.get("role"),
            },
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "DATASET_ACCESS_DENIED",
                "message": "You do not have access to this dataset",
            },
        )
    return dataset


def role_label(role: str) -> str:
    return ROLES.get(role, role)


def available_roles() -> Iterable[str]:
    return ROLES.keys()
