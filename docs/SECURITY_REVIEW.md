# ZEIN Security Review

Date: 2026-12-04. Scope: backend API, frontend, uploads, dependencies, secrets,
access control. This is an MVP review, not a formal penetration test.

## Summary

No unresolved **critical** finding. One **high** finding is **dev-only** (Vite
dev server) and accepted with mitigation; production dependencies and the
backend dependency set are clean. Cross-organisation access is denied and tested.

## Findings

| # | Area | Finding | Severity | Status |
|---|---|---|---|---|
| 1 | Secrets | No active credentials/keys in repo or history; only `.env.example` tracked; `.env`, `*.local` gitignored | High (if present) | **Clear** |
| 2 | JWT | Demo default secret is 48 bytes; override via `ZEIN_JWT_SECRET`; no leaked token found | Medium | Clear for demo; rotate for real deployment |
| 3 | CORS | Explicit allowlist for localhost/127.0.0.1 dev ports; verified `evil.example` rejected | Medium | **Clear** |
| 4 | Uploads | CSV extension, 10 MB cap, empty-file rejection, filename basename sanitisation, encoding fallback, row validation + quarantine | High | **Clear** |
| 5 | Malware scanning | Not implemented (CSV-only, synthetic demo) | Medium | Accepted for MVP |
| 6 | AuthN/AuthZ | JWT + roles on every protected route; deny-by-default; dataset/organisation scope enforced at the repository boundary | Critical | **Clear** — `tests/test_access_control.py` |
| 7 | Admin bypass | Platform admin cannot read restricted institution datasets | High | **Clear** — tested |
| 8 | Errors | Unified envelope; no stack traces/credentials returned to clients | Medium | **Clear** |
| 9 | Audit | Privileged actions and denied dataset access are recorded; append-only intent documented | Medium | Clear (enforce DB grant in Postgres) |
| 10 | Backend deps | `pip-audit -r requirements.txt`: **no known vulnerabilities** (pytest upgraded to 9.2.0) | High | **Clear** |
| 11 | Frontend prod deps | `npm audit --omit=dev`: **0 vulnerabilities**; react-router upgraded to 7.18.7 | High | **Clear** |
| 12 | Frontend dev deps | `vite` high + `esbuild` moderate advisories apply to the dev server only, not the production bundle | High | **Accepted** — dev server bound to `127.0.0.1`; not in production build; revisit Vite 8 upgrade |
| 13 | Rate limiting | Not implemented | Low | Accepted for demo; add before public deployment |
| 14 | DB permissions | Dedicated schema not exposed via PostgREST; least-privilege role guidance in `SUPABASE_SETUP.md` | High | Partially implemented (role SQL provided) |
| 15 | HTTPS | Deployment responsibility (nginx/Supabase TLS) | High | Configure at deployment |

## Evidence / commands

```powershell
# secrets scan (run from repo root)
Get-ChildItem -Recurse -File | Where-Object { $_.FullName -notmatch '\\(node_modules|\.venv|\.git|data)\\' } |
  Select-String -Pattern 'PRIVATE KEY','ghp_','AKIA','password\s*=\s*[''"]'

# backend dependencies
backend\.venv\Scripts\python.exe -m pip_audit -r backend\requirements.txt

# frontend dependencies
cd frontend; npm audit --omit=dev
```

## Access-control evidence

`backend/tests/test_access_control.py` creates two organisations and verifies,
through direct API calls:

- own-organisation dataset read → 200
- cross-organisation dataset read → **403**
- dataset listing does not disclose the other organisation
- direct observation/lineage enumeration → **403**
- cross-organisation upload/submission → **403**
- platform admin reading a restricted dataset → **403**
- denial recorded in the audit log

## Release decision

- **GO** for competition demo from a security standpoint.
- Dev-only Vite high accepted with localhost binding; production bundle audited clean.
- Before any public/real-data deployment: add rate limiting, upload malware
  scanning, enforce least-privilege DB role, enable HTTPS, and complete a formal
  security review.
