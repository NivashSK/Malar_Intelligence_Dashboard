# Malar Silks — Final Delivery Report

## A. Project Summary

Built the **Malar Silks — Internal Retail Management & Intelligence System**, a complete, security-hardened, database-connected internal enterprise web application in `d:\Malar Projects\DBCON`.

- **Frontend:** Next.js 16.5.3, React 19, TypeScript, Tailwind CSS v4 (`@tailwindcss/postcss`), Recharts, Lucide icons (`Cormorant Garamond` + `Inter`, deep navy `#0F1E36`, warm ivory `#FAF8F3`, antique gold `#B89246`).
- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2.1, pyodbc, Pydantic v2, Argon2id (`argon2-cffi`), ReportLab (A4 PDF), OpenPyXL (Excel).
- **Databases:**
  - `MEDAUDDBRPOS7` (17.0 GB GoFrugal RayMedi RPOS7 SQL Server database) — **strictly read-only**.
  - `MALAR_SILKS_APP` (separate SQL Server database on `MSI\SQLEXPRESS`) — authentication, RBAC, sessions, settings, append-only hash-chained audit logs, and indexed reporting mart tables (`293,463` synced rows).
- **SQL Server MCP Server:** Custom strictly read-only MCP server (`mcp_server/sql_mcp_server.py`) registered in `C:\Users\nivas\.gemini\config\mcp_config.json` as `malar-silks-sql`, plus a bundled single-file MCP App UI (`mcp_server/ui/dist/index.html`, `@modelcontextprotocol/ext-apps`).
- **Multi-DB Readiness:** `ERP_EXTRA_SOURCES_JSON` allows adding future active/historical read-only SQL Server databases without rewriting backend logic.

---

## B. Database Analysis Summary

Full 10-section report: [DATABASE_ANALYSIS.md](file:///d:/Malar%20Projects/DBCON/docs/DATABASE_ANALYSIS.md).

- **Server / DB:** `MSI\SQLEXPRESS` (SQL Server 2025 Express, `17.0.1000.7`), `MEDAUDDBRPOS7`, **17,370.31 MB**, `compatibility_level = 100`.
- **Schema Shape:** 190 tables, 4 views, 24 stored procedures, 3 functions, 171 audit triggers, **0 declared foreign keys**. Major tables are SQL Server heaps with only `idx_hq_timestamp`.
- **Data Window:** `2022-04-01` to `2025-06-09` (1,031,369 `New` bills + 1,664 `CANCEL` rows; **₹125.58 Cr** total sales across 3.2 years).
- **Verified Indian FY Totals (Apr–Mar):**
  - FY 2022-23: 329,700 bills · ₹38.22 Cr
  - FY 2023-24: 328,141 bills · ₹40.69 Cr
  - FY 2024-25: 315,640 bills · ₹39.25 Cr
  - FY 2025-26 *(Apr 1 – Jun 9)*: 57,888 bills · ₹7.42 Cr
- **Showroom / Division Mapping (configurable in `MALAR_SILKS_APP.app_branch_config`):**
  - `SILKS` → `mbh_locaid = 1` (**STORE / Main Showroom**, ₹91.62 Cr, avg bill ₹1,735, `R ...` Readymades/Silks/Apparel)
  - `MATCHING` → `mbh_locaid IN (3, 4)` (**First & Ground Floor MCP**, ₹16.67 Cr, avg bill ₹458–473, `C ...` Cutpiece/Cambric/Blousebit/Falls)
  - `THULASI_MALAR` → `mbh_locaid = 5` (**Thulasi Malar**, ₹17.29 Cr, mixed)
  - `WAREHOUSE` → `mbh_locaid IN (2, 6, 7, 8)` (Ashtalakshmi Godown, Hari Vallabi Godown, Diwali, Shri)
- **Data Limitations Handled Honestly:**
  1. Snapshot ends `2025-06-09`; dashboards anchor clearly to the latest business day and display a snapshot notice.
  2. `Med_item_Hdr.MIH_ITEM_TOT_STOCK` is `0` for all 113 items — Inventory displays **transaction-derived flow movement** (clearly labeled as NOT physical shelf stock).
  3. Card/UPI/Wallet/Cheque tender columns are `0` in this audit DB snapshot; only `MBH_CASH_AMT` on `MS`/`R` bills is recorded.
  4. 0.77% of `med_bill_dtl` rows reference legacy item codes `< 864` absent from `Med_item_Hdr` (displayed as `Legacy Item #<code>`).

---

## C. Module Implementation Report

| Module | Status | Notes |
|---|---|---|
| SQL Server MCP Server + UI Bundle | **Implemented** | Strictly read-only, 8 tools, mutation guards verified, bundled `@modelcontextprotocol/ext-apps` UI (`ui://malar-sql-explorer/app.html`) |
| Authentication & Session Security | **Implemented** | Argon2id, HTTP-only cookies, DB-backed opaque sessions, CSRF header verification, inactivity auto-logout, IP throttling, 5-attempt lockout, change/reset password |
| Dashboard | **Implemented** | Anchor-day/prev-day/monthly/Indian-FY KPIs, returns/cancels, daily trend area chart, category donut, showroom bar chart, top products, live recent transactions + bill modal |
| Sales Management | **Implemented** | Daily/weekly/monthly/quarterly/calendar-year/Indian-FY reports, branch/product/salesman/payment tabs, CSV & Excel exports, honest data-quality banners |
| Inventory & Stock Flow | **Implemented** | Transaction-derived inward/outward flow, velocity classes (Fast/Medium/Slow/Dormant), search/filter/sort/pagination, inter-branch transfer routes (`MED_SDN_HDR`), recent physical audits (`PhysicalInv_Head`), Excel export |
| Customer Management | **Implemented** | Indexed 260,594 billed customer profiles, repeat/single/walk-in segments, search by name/phone/city/code, live bill-history drill-down modal, CSV export |
| Bill Retrieval & Duplicate PDF | **Implemented** | Search by bill no, printed ref, customer name, mobile, branch, date range, cancelled toggle; A4 custom Malar Silks duplicate copy preview + print + ReportLab PDF with `DUPLICATE COPY` banner |
| Business Comparisons | **Implemented** | Indian FY (Apr–Mar), YoY, MoM, Quarterly, Branch-vs-Branch, zero-baseline safe growth (`N/A`), category diff table, full FY matrix |
| User Management | **Implemented** | Create, edit, activate/deactivate, assign roles (`SUPER_ADMIN`, `ADMIN`, `BRANCH_MANAGER`, `STAFF`), branch scoping, reset password (revokes sessions) |
| Audit Logs | **Implemented** | Searchable, filterable, paginated viewer backed by append-only SHA-256 hash-chained `app_audit_logs` |
| Application Settings | **Implemented** | Business profile, session policy, duplicate bill template, branch-to-locaid mapping viewer, manual read-only ERP sync trigger & history |

---

## D. Authentication & Security Report

- **Password Hashing:** Argon2id (`time_cost=3, memory_cost=65536, parallelism=2`). Zero plain-text passwords; zero hardcoded default production passwords.
- **Sessions:** Cryptographically random opaque tokens stored hashed (SHA-256) in `app_sessions`, delivered via `HttpOnly`, `SameSite=Lax` cookie (`COOKIE_SECURE=true` ready for HTTPS deployment). Configurable session lifetime & inactivity timeout (default 30 min idle auto-logout).
- **CSRF Protection:** Synchronizer token (`X-CSRF-Token`) checked via `hmac.compare_digest` on all state-changing cookie-authenticated requests.
- **Brute-Force Protection:** Per-account lockout (5 failed attempts → 15-min lockout, HTTP 423) + IP throttling (20 failed attempts → HTTP 429).
- **RBAC & Branch Isolation:** Backend-enforced `require_permission(...)` and `scope_locaids(...)` on every API endpoint. Frontend hides unauthorized navigation items for UX only.
- **SQL Injection & ERP Safety:** All SQL queries use bound parameters (`?`) and strict sort-column allowlists. `erp_db.py` and `sql_mcp_server.py` block all DML/DDL/multi-statement queries.
- **HTTP Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store` on `/api/auth`.
- **Audit Logging:** Append-only SHA-256 hash-chained entries covering login success/failure/lockout, logout, password change/reset, user CRUD, bill retrieval, duplicate bill PDF print, report view/export, settings update, and sync trigger.

---

## E. Testing Report (Actual Executed Results)

| Test Area | Tests Performed | Passed | Failed | Status |
|---|---:|---:|---:|---|
| Database (Live SQL Server + MCP) | 12 | 12 | 0 | **PASS** *(real `MEDAUDDBRPOS7` + `MALAR_SILKS_APP`)* |
| Authentication & Security (Unit) | 5 | 5 | 0 | **PASS** *(isolated temp SQLite app DB; real FastAPI TestClient)* |
| Frontend Build, Routes & CSS | 12 routes + CSS bundle | 12 | 0 | **PASS** *(`next build` zero warnings; fixed missing `@tailwindcss/postcss`)* |
| Business Logic (FY reconciliation) | Included in SQL integration | — | 0 | **PASS** *(exact penny-for-penny match vs live `med_bill_hdr`)* |
| Reports & Exports (CSV/XLSX) | Included in E2E live suite | — | 0 | **PASS** *(verified real FY CSV & XLSX binary signatures)* |
| Bill Retrieval & PDF Generation | Included in SQL + E2E | — | 0 | **PASS** *(real bill `#1257632424` & `#1258428410` `%PDF` verified)* |
| End-to-End API (13 steps via proxy) | 13 | 13 | 0 | **PASS** *(real Next.js → FastAPI → SQL Server stack)* |
| Visual Browser E2E (Chrome DevTools) | 0 | 0 | 0 | **BLOCKED** *(Chrome remote debugging `DevToolsActivePort` not active on host)* |

**Real Bugs Caught & Fixed During QA:**
1. `sql_mcp_server.py`: `STRING_AGG ... WITHIN GROUP` failed under `MEDAUDDBRPOS7` `compatibility_level = 100`; replaced with Python-side aggregation over `sys.index_columns`.
2. `sync_mart.py`: `MED_SR_DTl` uses `msr_Loca_fk` (not `Msr_locaid`); updated column reference.
3. SQLAlchemy SQL Server compatibility: `.is_(True)` / `.is_(False)` compiles to invalid `IS 1` / `IS 0` on SQL Server; fixed all 10 occurrences across 4 files to `== True` / `== False`.
4. Frontend styling: `create-next-app` installed `@tailwindcss/turbopack` without `@tailwindcss/postcss`, preventing Tailwind v4 utility generation; installed `@tailwindcss/postcss`, added `postcss.config.mjs`, rebuilt cleanly (CSS bundle grew from 13 KB fonts-only to **41.6 KB** with all utilities).

---

## F. Running the Application

- **Local URL:** `http://127.0.0.1:3000` (API at `http://127.0.0.1:8000`, proxied transparently via Next.js `/api/*` rewrites).
- **MCP Server Config:** `C:\Users\nivas\.gemini\config\mcp_config.json` (`malar-silks-sql`), reading `d:\Malar Projects\DBCON\mcp_server\.env`.
- **Initial Super Admin Creation (run once — no default password shipped):**
  ```powershell
  d:\Malar Projects\DBCON\.venv\Scripts\python.exe "d:\Malar Projects\DBCON\backend\scripts\create_super_admin.py" --username admin --email admin@malarsilks.local --full-name "Malar Silks Admin"
  ```
- **Refresh Reporting Mart (recommended off-peak):**
  ```powershell
  d:\Malar Projects\DBCON\.venv\Scripts\python.exe "d:\Malar Projects\DBCON\backend\scripts\sync_reporting_mart.py"
  ```
- **Startup Commands:** See [README.md](file:///d:/Malar%20Projects/DBCON/README.md).

---

## G. Final Assessment

- **Application functional:** Yes — both backend (`127.0.0.1:8000`) and frontend (`127.0.0.1:3000`) are running live and verified.
- **Real SQL Server integration:** Yes — strictly read-only connection to `MEDAUDDBRPOS7` (17 GB) and separate read/write `MALAR_SILKS_APP` (293,463 synced rows, FY totals reconciled exactly).
- **Authentication & RBAC:** Yes — Argon2id, sessions, CSRF, lockout, branch isolation, and append-only hash-chained audit logs all verified.
- **Deployment readiness:** Ready for internal LAN/reverse-proxy deployment after:
  1. Creating the initial Super Admin account via `create_super_admin.py`.
  2. Placing behind HTTPS and setting `COOKIE_SECURE=true` and `ENVIRONMENT=production` in `backend/.env`.
  3. Scheduling `sync_reporting_mart.py` during off-peak hours (or pointing `ERP_SQL_HOST`/`DATABASE` to a live read replica).
  4. Performing a quick interactive browser visual check in Chrome (since Chrome remote debugging was unavailable for automated screenshot inspection).
