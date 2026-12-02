"""Small shared helpers used across the ZEIN backend."""

from __future__ import annotations

import calendar
import hashlib
import uuid
from datetime import date, datetime, timezone


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def month_bounds(month: str) -> tuple[str, str]:
    """Return (first_day, last_day) ISO dates for a ``YYYY-MM`` month."""
    year, mon = (int(part) for part in month.split("-"))
    last_day = calendar.monthrange(year, mon)[1]
    return f"{year}-{mon:02d}-01", f"{year}-{mon:02d}-{last_day:02d}"


def normalize_name(value: str) -> str:
    return " ".join(str(value).strip().lower().replace("_", " ").split())


def parse_iso_date(value: object) -> date | None:
    try:
        return datetime.strptime(str(value).strip()[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def parse_month(value: object) -> str | None:
    """Validate a ``YYYY-MM`` value and return it normalised, else None."""
    text = str(value).strip()
    try:
        datetime.strptime(text, "%Y-%m")
    except (ValueError, TypeError):
        return None
    return text


def days_between(iso_a: str | None, iso_b: str | None) -> int | None:
    if not iso_a or not iso_b:
        return None
    try:
        a = datetime.fromisoformat(iso_a.replace("Z", "+00:00"))
        b = datetime.fromisoformat(iso_b.replace("Z", "+00:00"))
    except ValueError:
        return None
    return abs((b - a).days)
