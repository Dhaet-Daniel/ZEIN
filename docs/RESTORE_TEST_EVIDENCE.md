# Restore test evidence (JSON store)

- Date (UTC): `2026-12-05T14:45:11.325675+00:00`
- Method: `scripts/backup_restore_test.py` (copies live data, corrupts a
  working copy, restores the backup, verifies through the real `Store` loader).
- Live data directory: `C:\Users\Dhaet Daniel\Desktop\Projects\ZEIN\backend\data`
- Backup SHA-256: `03e3045a01d3053b63d88d33a191bee9809a068aea0bc614693a8927e25782d1`
```
counts after restore
users                  7
organizations          5
datasets               5
ingestion_jobs         6
quality_issues         5
observations           8372
forecast_runs          3
forecast_values        15
```

- Observations in corrupted store (expected 0): `0`
- Observations after restore (expected > 0): `8372`
- Restored file hash matches backup: `True`
- Result: **PASS**

This proves the documented JSON backup/restore procedure works for the
current environment. PostgreSQL/Supabase backup/restore commands are in
`docs/OPERATIONS_RUNBOOK.md`; they require a live database and were not
executed in this environment.
