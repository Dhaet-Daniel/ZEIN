"""Create the ZEIN schema/tables in PostgreSQL (e.g. Supabase).

Usage (from the repo root):

    backend/.venv/Scripts/python.exe scripts/init_postgres.py --dsn "<connection string>"

or set ZEIN_DATABASE_URL and run without --dsn. Use --reset to drop and recreate
the schema (destructive). After applying, start the API with:

    ZEIN_STORE=postgres
    ZEIN_DATABASE_URL=<connection string>
    ZEIN_DB_SCHEMA=zein
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.postgres_schema import apply_migrations  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply the ZEIN PostgreSQL schema")
    parser.add_argument("--dsn", default=os.getenv("ZEIN_DATABASE_URL"))
    parser.add_argument("--schema", default=os.getenv("ZEIN_DB_SCHEMA", "zein"))
    parser.add_argument(
        "--sql",
        default=None,
        help="Apply only this SQL file instead of the ordered migration chain",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="DROP the target schema first (destructive) before recreating it",
    )
    args = parser.parse_args()

    if not args.dsn:
        print(
            "No DSN provided. Pass --dsn or set ZEIN_DATABASE_URL to the Supabase "
            "connection string (Session pooler recommended).",
            file=sys.stderr,
        )
        return 2

    tables = apply_migrations(
        args.dsn,
        schema=args.schema,
        sql_path=args.sql,
        reset=args.reset,
    )
    print(f"Applied schema '{args.schema}' ({len(tables)} tables).")
    print("Tables:", ", ".join(tables))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
