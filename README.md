# Malar Silks — Internal Retail Management & Intelligence System

Enterprise internal retail management, analytics, stock-flow visibility, customer intelligence, duplicate bill PDF generation, and RBAC platform built on real GoFrugal RayMedi RPOS7 SQL Server data (`MEDAUDDBRPOS7`, **strictly read-only**).

## Project Structure

```
d:\Malar Projects\DBCON\
├── mcp_server/                  # Strictly read-only SQL Server MCP server + bundled UI app
│   ├── sql_mcp_server.py        # FastMCP / MCPServer (read-only SQL guard + 8 tools + UI resource)
│   ├── test_mcp.py              # MCP verification & negative mutation-blocking tests
│   └── ui/                      # Single-file @modelcontextprotocol/ext-apps explorer bundle
├── backend/                     # Python FastAPI + SQLAlchemy + pyodbc + Argon2id + ReportLab
│   ├── app/
│   │   ├── main.py              # App entry point, CORS, security headers, global error handling
│   │   ├── config.py            # Server-side Pydantic Settings (multi-DB ready)
│   │   ├── db/                  # app_db (MALAR_SILKS_APP), erp_db (read-only MEDAUDDBRPOS7), sync_mart
│   │   ├── core/                # security (Argon2id/sessions/CSRF/throttle), permissions (RBAC), audit (SHA-256 chain)
│   │   ├── services/            # analytics, inventory, customers, bills (A4 PDF), exports (CSV/XLSX)
│   │   └── routers/             # auth, health, dashboard, sales, inventory, customers, bills, comparisons, users, audit, settings
│   └── scripts/
│       ├── init_app_db.py       # Creates separate MALAR_SILKS_APP DB, tables, indexes, roles, defaults
│       ├── create_super_admin.py# Secure interactive CLI to bootstrap initial Super Admin (no default password!)
│       └── sync_reporting_mart.py# Runs full read-only sync from MEDAUDDBRPOS7 -> MALAR_SILKS_APP
├── frontend/                    # Next.js 16 + React + TypeScript + Tailwind CSS v4 + Recharts
│   └── src/app/                 # /login, /dashboard, /sales, /inventory, /customers, /bills, /comparisons, /users, /audit-logs, /settings
├── docs/
│   ├── DATABASE_ANALYSIS.md     # Complete 10-section GoFrugal schema & data-quality report
│   ├── ARCHITECTURE.md          # Multi-DB, security, and reporting mart architecture
│   └── FINAL_DELIVERY_REPORT.md # Comprehensive delivery & QA report
└── tests/
    ├── test_sql_integration.py  # Live read-only SQL Server integration tests
    ├── test_backend_unit.py     # Unit, auth, Argon2id, CSRF, RBAC, lockout tests
    └── e2e_api_live.py          # Full 13-step live end-to-end test via Next.js proxy
```

## Quick Start

### 1. First-time setup (already executed on this machine)
```powershell
uv venv .venv --python 3.11
uv pip install --python .\.venv\Scripts\python.exe -r backend\requirements.txt
.\.venv\Scripts\python.exe backend\scripts\init_app_db.py
.\.venv\Scripts\python.exe backend\scripts\sync_reporting_mart.py
```

### 2. Create the initial Super Admin account (required before first login)
No default production password is hardcoded anywhere. Run securely in your terminal:
```powershell
.\.venv\Scripts\python.exe backend\scripts\create_super_admin.py --username admin --email admin@malarsilks.local --full-name "Malar Silks Admin"
```
Password policy: minimum 10 characters, uppercase, lowercase, digit, and special character.

### 3. Start Backend & Frontend
```powershell
# Terminal 1 — FastAPI Backend (port 8000)
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Next.js Frontend (port 3000)
npm --prefix frontend run start -- -H 127.0.0.1 -p 3000
```
Open: **http://127.0.0.1:3000**

## Key Safety Notes
- `MEDAUDDBRPOS7` is **never modified** — all ERP access uses `ApplicationIntent=ReadOnly`, `readonly=True`, `LOCK_TIMEOUT 15000`, and a regex SQL guard blocking any non-`SELECT`/`WITH` statements.
- Application auth, users, permissions, settings, audit logs, and indexed reporting mart tables live in the **separate** `MALAR_SILKS_APP` SQL Server database.
