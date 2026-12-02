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

    def dependency(user: dict = Depends(get_current_user)) -> dict:
        if user.get("role") not in allowed:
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


def role_label(role: str) -> str:
    return ROLES.get(role, role)


def available_roles() -> Iterable[str]:
    return ROLES.keys()
