# ZEIN Operations & Recovery Runbook

Audience: the ZEIN team. Covers the two persistence modes:
**JSON store** (default local/demo) and **PostgreSQL/Supabase**.

Primary/backup incident owners: **TBD — assign before the competition.**
RPO/RTO/retention are **not** agreed SLAs; do not present them as such.

---

## 1. Health checks

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Then sign in and check `/api/v1/dashboard/overview`, `/api/v1/datasets`,
`/api/v1/freshness`. For the JSON store, counts live in
`backend/data/store.json`.

Expected demo baseline: 7 users, 5 datasets, **8,372 observations**, 4 quality
issues, 2 forecast runs.

---

## 2. JSON store (default mode)

### Backup

1. Stop the API.
2. Copy the store and raw uploads:
```powershell
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
New-Item -ItemType Directory -Force "backups\$stamp" | Out-Null
Copy-Item "backend\data\store.json" "backups\$stamp\"
Copy-Item -Recurse "backend\data\raw" "backups\$stamp\raw"
Get-FileHash "backups\$stamp\store.json" -Algorithm SHA256
```
3. Copy `backups\<stamp>` off the machine (encrypted drive/approved storage).

### Restore

1. Stop the API.
2. Copy the backup back:
```powershell
Copy-Item "backups\<stamp>\store.json" "backend\data\store.json" -Force
Copy-Item -Recurse -Force "backups\<stamp>\raw\*" "backend\data\raw\"
```
3. Start the API, run the health checks, and verify the expected counts.

### Restore test (performed)

```powershell
backend\.venv\Scripts\python.exe scripts\backup_restore_test.py
```

Result: **PASS** — corrupted working copy loaded 0 observations; restored file
hash matched the backup and 8,372 observations were recovered. Evidence:
`docs/RESTORE_TEST_EVIDENCE.md`.

---

## 3. PostgreSQL / Supabase mode

### Backup

```powershell
$env:PGPASSWORD = "<db password>"
pg_dump "$env:ZEIN_DATABASE_URL" -Fc -f "zein-$(Get-Date -Format yyyyMMdd-HHmmss).dump"
```

Also rely on the Supabase plan's automated backups/PITR (verify the plan).

### Restore

1. Stop the API.
2. Restore into a clean database/schema:
```powershell
pg_restore --clean --if-exists --no-owner -d "$env:ZEIN_DATABASE_URL" "zein-<stamp>.dump"
```
3. Start the API and run the acceptance counts:
```sql
select count(*) from zein.users;         -- 7
select count(*) from zein.datasets;      -- 5
select count(*) from zein.observations;  -- 8372
```
4. For a fresh rebuild instead: `backend\.venv\Scripts\python.exe scripts\init_postgres.py --reset`.

> A PostgreSQL restore test requires a live database and was **not** executed in
> the authoring environment. Perform one before relying on this path.

### Raw uploads

- JSON mode: `backend/data/raw/`.
- PostgreSQL mode: move to a private Supabase Storage bucket and keep the object
  key in `ingestion_jobs.raw_file_path`.

---

## 4. Configuration recovery

Configuration is environment-based and is **never committed** (`.env` is
gitignored; only `.env.example` is tracked). Keep a copy of the required values
in the team's approved secret store:

`ZEIN_STORE`, `ZEIN_DATABASE_URL`, `ZEIN_DB_SCHEMA`, `ZEIN_JWT_SECRET`,
`ZEIN_CORS_ORIGINS`, `VITE_API_BASE`.

---

## 5. Failed ingestion recovery

1. Open `GET /api/v1/ingestion-jobs/{id}` and inspect `status`,
   `error_summary` and `quality_issues`.
2. Correct the source file and re-upload through the UI/API.
3. Re-upload is safe: duplicate detection is dataset-scoped and the raw batch
   is preserved. Accepted/rejected counts and lineage remain traceable.
4. Never delete failed jobs or quality issues manually; they are audit evidence.

---

## 6. Demo reset (competition)

Admin-only, isolated to synthetic sample datasets (datasets with
`is_synthetic=true` and a `sample_file`). It clears demo observations, batches,
quality issues, demo forecast runs and demo-derived recommendations, then
re-ingests the approved samples and rebuilds forecasts/ERE outputs.

```powershell
# as admin
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/demo/reset `
  -Headers @{ Authorization = "Bearer $token" }
```

Also available as **Reset demo data** on the Data Integration page.
It never deletes users, organisations, reference data, non-demo datasets,
non-demo observations, or audit history. Repeated resets are tested
(`backend/tests/test_demo_reset.py`).

---

## 7. Incident response

1. **Detect & record** — capture time, symptom, affected service, error IDs.
2. **Assess** — read-only first: `/health`, logs, counts, recent audit events.
3. **Contain** — stop writes, revoke exposed credentials, isolate the instance.
4. **Recover** — restore the last verified backup (section 2/3) or roll back the
   deployment; restart the API.
5. **Verify** — health checks, login, dataset/observation counts, one forecast
   and one ERE call.
6. **Notify** — incident owner informs stakeholders; no secrets in tickets.
7. **Learn** — blameless review and follow-up tasks.

| Scenario | First action |
|---|---|
| API outage | Check `/health`, process, port 8000, logs; restart. |
| Corrupted store/DB | Stop writes; restore latest verified backup. |
| Failed ingestion | Diagnose job; correct file; retry (idempotent). |
| Credential exposure | Rotate `ZEIN_JWT_SECRET` / DB password; invalidate sessions. |
| Security incident | Preserve audit logs; contain; rotate; notify owner. |
| Failed deployment | Roll back image/config; restore DB if migrations changed data. |

---

## 8. Known limitations

- PostgreSQL/Supabase backup/restore not yet rehearsed (path documented).
- Ingestion is not wrapped in one transaction across job/version/observation
  writes (bulk insert is atomic).
- No approved RPO/RTO/retention SLAs yet.
