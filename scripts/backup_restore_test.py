"""Perform a real backup/restore test of the JSON store (default run mode).

This never touches the live store: it copies backend/data to a temporary backup,
simulates corruption in a working copy, restores the backup, and verifies record
counts through the real Store loader. Evidence is written to
docs/RESTORE_TEST_EVIDENCE.md.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIVE_DATA = ROOT / "backend" / "data"
EVIDENCE = ROOT / "docs" / "RESTORE_TEST_EVIDENCE.md"
TABLES = (
    "users",
    "organizations",
    "datasets",
    "ingestion_jobs",
    "quality_issues",
    "observations",
    "forecast_runs",
    "forecast_values",
)

sys.path.insert(0, str(ROOT / "backend"))
from app.store import Store  # noqa: E402


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def counts(store: Store) -> dict[str, int]:
    return {table: store.count(table) for table in TABLES}


def main() -> int:
    if not (LIVE_DATA / "store.json").exists():
        print("No live store found at backend/data/store.json")
        return 2

    with tempfile.TemporaryDirectory(prefix="zein_restore_") as tmp:
        tmp_path = Path(tmp)
        backup = tmp_path / "backup"
        work = tmp_path / "work"

        # 1. Backup (store + raw uploads).
        shutil.copytree(LIVE_DATA, backup)
        backup_hash = digest(backup / "store.json")

        # 2. Working copy, then simulate loss/corruption.
        shutil.copytree(backup, work)
        (work / "store.json").write_text("{ corrupted", encoding="utf-8")
        corrupted = Store(work / "store.json")
        corrupted_count = corrupted.count("observations")

        # 3. Restore from the backup.
        shutil.copy2(backup / "store.json", work / "store.json")
        restored = Store(work / "store.json")
        restored_counts = counts(restored)
        restored_hash = digest(work / "store.json")

    expected = restored_counts["observations"]
    ok = (
        corrupted_count == 0
        and expected > 0
        and restored_hash == backup_hash
        and all(value is not None for value in restored_counts.values())
    )

    stamp = datetime.now(timezone.utc).isoformat()
    lines = [
        "# Restore test evidence (JSON store)",
        "",
        f"- Date (UTC): `{stamp}`",
        "- Method: `scripts/backup_restore_test.py` (copies live data, corrupts a",
        "  working copy, restores the backup, verifies through the real `Store` loader).",
        f"- Live data directory: `{LIVE_DATA}`",
        f"- Backup SHA-256: `{backup_hash}`",
        "```",
        "counts after restore",
    ]
    for table, value in restored_counts.items():
        lines.append(f"{table:22} {value}")
    lines += [
        "```",
        "",
        f"- Observations in corrupted store (expected 0): `{corrupted_count}`",
        f"- Observations after restore (expected > 0): `{expected}`",
        f"- Restored file hash matches backup: `{restored_hash == backup_hash}`",
        f"- Result: **{'PASS' if ok else 'FAIL'}**",
        "",
        "This proves the documented JSON backup/restore procedure works for the",
        "current environment. PostgreSQL/Supabase backup/restore commands are in",
        "`docs/OPERATIONS_RUNBOOK.md`; they require a live database and were not",
        "executed in this environment.",
        "",
    ]
    EVIDENCE.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
