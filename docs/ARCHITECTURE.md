# Malar Silks — System Architecture

## Overview

```
┌──────────────────────────────────┐
│   Browser (Next.js 16 / React)   │
│  Deep Navy · Ivory · Gold UI     │
│  Recharts · Enterprise Tables    │
└────────────────┬─────────────────┘
                 │ HTTPS / HTTP-only Session Cookie + CSRF Header
                 ▼
┌──────────────────────────────────┐
│   FastAPI Backend (Python 3.11)  │
│  Argon2id · RBAC · Audit · PDF   │
│  Connection Pool · Timeouts      │
└───────┬──────────────────┬───────┘
        │ Read-Only Pool   │ Read/Write Pool
        │ (No DDL/DML)     │ (Auth, RBAC, Audit,
        ▼                  │  Settings, Reporting Mart)
┌────────────────────┐     ▼
│  MEDAUDDBRPOS7     │   ┌────────────────────────┐
│  (GoFrugal RPOS7   │   │  MALAR_SILKS_APP       │
│   17 GB Audit DB)  │   │  (Separate SQL Server  │
│  [STRICT READONLY] │   │   App + Reporting DB)  │
└────────────────────┘   └────────────────────────┘
```

## Multi-Database Readiness (Active + Historical)

The backend configures `ERP_SOURCES` via JSON/environment settings:
- Current: Single source `active` pointing to `MEDAUDDBRPOS7`.
- Future: Add `historical_2022_2024` etc. to `ERP_SOURCES` with zero rewrite — the reporting sync ETL and bill lookup service iterate configured read-only sources transparently.

## Security Boundaries
1. **Browser never touches SQL Server.** All DB connections and credentials live strictly server-side.
2. **Every endpoint enforces backend RBAC permissions** via FastAPI dependencies (`require_permission(...)` + branch scope filtering).
3. **GoFrugal DB safety:** `erp_db.py` connects with `ApplicationIntent=ReadOnly`, `readonly=True`, `LOCK_TIMEOUT 15000`, and a SQL safety assertion blocking any non-`SELECT`/`WITH` statements.
4. **Tamper-evident Audit Logs:** `audit_logs` is append-only through the application API (no UPDATE/DELETE endpoints exist) and records SHA-256 hash chaining (`prev_hash` → `entry_hash`) for integrity verification.
