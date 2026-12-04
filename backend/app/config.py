"""Runtime configuration for the ZEIN MVP backend.

The MVP intentionally keeps configuration dependency-free (environment
variables only) so it can run without a database. Persistence is provided by
the JSON repository; a PostgreSQL implementation of the same repository
contract can be dropped in later (see docs/DB_INTEGRATION.md).
"""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    app_name: str = "ZEIN Economic Intelligence Network API"
    api_v1_prefix: str = "/api/v1"
    version: str = "0.1.0"

    # HS256 requires a key of at least 32 bytes for adequate security. The fallback
    # is a demo-only value and must be overridden with a random secret outside the MVP.
    jwt_secret: str = os.getenv(
        "ZEIN_JWT_SECRET", "zein-mvp-demo-only-secret-change-me-0123456789"
    )
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = int(os.getenv("ZEIN_ACCESS_TOKEN_MINUTES", "480"))

    data_dir: Path = Path(os.getenv("ZEIN_DATA_DIR", str(BACKEND_DIR / "data")))
    demo_datasets_dir: Path = Path(
        os.getenv("ZEIN_DEMO_DATASETS_DIR", str(REPO_ROOT / "datasets" / "sample"))
    )
    autoload_demo: bool = _env_bool("ZEIN_AUTOLOAD_DEMO", True)

    # Persistence backend: "json" (default, zero-dependency local dev) or
    # "postgres" (Supabase/PostgreSQL via ZEIN_DATABASE_URL).
    store_backend: str = os.getenv("ZEIN_STORE", "json").strip().lower()
    database_url: str | None = os.getenv("ZEIN_DATABASE_URL") or None
    db_schema: str = os.getenv("ZEIN_DB_SCHEMA", "zein").strip() or "zein"
    db_pool_min: int = int(os.getenv("ZEIN_DB_POOL_MIN", "1"))
    db_pool_max: int = int(os.getenv("ZEIN_DB_POOL_MAX", "10"))

    cors_origins: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "ZEIN_CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:4173,http://127.0.0.1:4173,"
            "http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if origin.strip()
    ]

    @property
    def store_path(self) -> Path:
        return self.data_dir / "store.json"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"


settings = Settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)
settings.raw_dir.mkdir(parents=True, exist_ok=True)
