# Running ZEIN against Supabase (PostgreSQL)

This is the operational guide for the database workstream. The backend now ships
a real PostgreSQL repository (`backend/app/postgres_store.py`) and a migration
(`db/migrations/0001_init.sql`); no domain code changes when switching backends.

## Architecture decision

- **Supabase is used as managed PostgreSQL.** The FastAPI backend connects
  directly with `psycopg` (not the JS/PostgREST client).
- **Application JWT/RBAC stays in the backend** for this MVP. Supabase Auth can
  replace it later; the token claims (`sub`, `role`, `org`) already line up.
- Tables live in a dedicated **`zein` schema**, which is *not* exposed by
  PostgREST (only `public` is by default), so the data is not accidentally public.
- **Raw CSV batches stay on disk** for now. Move them to Supabase Storage later
  and store the object key in `ingestion_jobs.raw_file_path`.

## How storage is mapped

Each table keeps the canonical application record in a `data jsonb` column —
exactly the dict the services pass to `Store` — so the API contract is preserved
byte-for-byte. Typed **generated columns** project the fields used for filters,
indexes and constraints, and **views** expose fully typed reads:

- `zein.v_observations` (typed observation read)
- `zein.weather_observations`, `zein.agriculture_observations`, `zein.market_observations`
- `zein.v_ingestion_jobs`, `zein.v_forecast_runs`

This deliberately reconciles the domain-table design in `ZEIN database.docx`
with the generic `observations` model the code actually uses: the docx's
`weather/agriculture/market_observations` are now views over one canonical table.

## 1. Create / open the project

In Supabase, create the project (choose the region closest to Zambia/your users)
and keep the database password safe.

## 2. Copy the connection strings

Dashboard → **Connect**:

- **Session pooler** URI → use for the running API (long-lived connections, IPv4-friendly).
- **Direct** URI → use for migrations if you prefer.
- Append `?sslmode=require` if it is not already present.

Do **not** hand-write the host — Supabase's pooler hostnames change. Copy the URI.

> If you use the **transaction pooler** (port 6543), psycopg's server-side
> prepared statements can fail. Prefer the **session pooler** for this API.

## 3. Apply the schema

From the repo root (PowerShell):

```powershell
$env:ZEIN_DATABASE_URL = "postgresql://...:...@.../postgres?sslmode=require"

backend\.venv\Scripts\python.exe scripts\init_postgres.py --reset
```

`--reset` drops and recreates the `zein` schema. Omit it after the first run.
The runner applies `db/migrations/NNNN_*.sql` in order; `0002_observation_natural_key.sql`
safely rebuilds the observation unique index so existing databases gain the
dataset-scoped natural key without deleting observations. The script prints the
25 base tables it created.

Do not run `0001_init_supabase.sql` against a populated schema: it intentionally
drops and recreates the schema for a clean SQL Editor install. Existing schemas
should use the migration runner (or `0002_observation_natural_key.sql`).

## 4. Run the API against Supabase

```powershell
$env:ZEIN_STORE = "postgres"
$env:ZEIN_DATABASE_URL = "postgresql://.../postgres?sslmode=require"
$env:ZEIN_DB_SCHEMA = "zein"

cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

On first start `seed_if_empty` seeds users/reference data and `ensure_demo`
ingests the five CSVs through the real pipeline (8,372 observations) and creates
the bootstrap forecasts, exactly as with the JSON store.

To go back to local JSON, unset `ZEIN_STORE` (or set it to `json`).

## 5. Verify

In the Supabase SQL Editor:

```sql
select count(*) from zein.users;              -- 7
select count(*) from zein.datasets;           -- 5
select count(*) from zein.observations;       -- 8372
select indicator_code, count(*)
from zein.observations
group by 1
order by 1;
select * from zein.v_observations limit 5;
select * from zein.v_ingestion_jobs order by started_at desc limit 5;
```

Expected indicator counts: rainfall/temperature 460 each, production/area/yield
1,380 each, market price 966, demand 1,380, availability 966.

API checks:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
# then sign in and hit /api/v1/dashboard/overview, /farmchain/summary, etc.
```

## 6. Optional: run the integration test against Supabase

The test creates a throwaway `zein_test_<random>` schema, applies the migration,
exercises `PostgresStore`, and drops the schema.

```powershell
$env:ZEIN_TEST_DATABASE_URL = "postgresql://.../postgres?sslmode=require"
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_postgres_store.py -q
```

## 7. Security hardening (recommended before sharing)

By default the app connects as the Supabase `postgres` user, which bypasses RLS.
For least privilege, create an application role (SQL Editor, as `postgres`):

```sql
create role zein_app login password 'REPLACE_STRONG_PASSWORD' noinherit;
grant connect on database postgres to zein_app;
grant usage on schema zein to zein_app;
grant select, insert, update, delete on all tables in schema zein to zein_app;
grant usage, select on all sequences in schema zein to zein_app;
alter default privileges in schema zein
  grant select, insert, update, delete on tables to zein_app;
alter default privileges in schema zein
  grant usage, select on sequences to zein_app;
alter role zein_app set search_path = zein, public;

-- audit is append-only for the application
revoke update, delete on zein.audit_events from zein_app;
```

Then set the API's `ZEIN_DATABASE_URL` to connect as `zein_app` (copy the same
URI and replace the username/password). Keep migrations running as `postgres` or
a dedicated migrator role.

Notes:
- The `zein` schema is not exposed via PostgREST, so anon/authenticated keys
  cannot read it. Do not add `zein` to the exposed schemas.
- If you later expose it, enable RLS **and** add policies; do not rely on RLS
  while connecting with a table-owner/service role.
- Keep the `service_role` key server-side only; never put it in the frontend.

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| `missing tables: ...` on startup | Run `scripts/init_postgres.py`; check `ZEIN_DB_SCHEMA` matches. |
| `password authentication failed` | Re-copy the URI from Connect; URL-encode special characters in the password. |
| `could not translate host name` / timeouts | Use the **session pooler** URI; direct connections may be IPv6-only. |
| `prepared statement ... already exists` | You are on the transaction pooler; use the session pooler. |
| `gen_random_uuid()` missing | Enable the `pgcrypto` extension in the SQL Editor (`create extension if not exists pgcrypto;`). Not required by the current migration, only for UUID defaults. |
| TLS errors | Keep `?sslmode=require` in the URI. |

## 9. Known limitations

- Ingestion writes are not wrapped in a single transaction yet. `bulk_insert` is
  atomic, but the job/version/observation sequence can partially apply on a
  process crash. Add a `Store.transaction()` wrapper before production use.
- Supabase free-tier projects pause on inactivity; wake the project before demos.
- Backup/restore, PITR and retention depend on the Supabase plan — verify before
  relying on them.
