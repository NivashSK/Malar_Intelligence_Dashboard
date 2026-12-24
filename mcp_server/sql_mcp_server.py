"""Strictly Read-Only SQL Server MCP Server for Malar Silks GoFrugal DB analysis."""

from __future__ import annotations

import decimal
import datetime
import os
import re
import uuid
from pathlib import Path
from typing import Any

import pyodbc
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

# Load configuration from .env file (never hardcode credentials)
_ENV_FILE = os.environ.get("SQL_SERVER_ENV_FILE") or str(Path(__file__).with_name(".env"))
if Path(_ENV_FILE).exists():
    load_dotenv(_ENV_FILE, override=False)

_HOST = os.environ.get("SQL_SERVER_HOST", "")
_DATABASE = os.environ.get("SQL_SERVER_DATABASE", "")
_DRIVER = os.environ.get("SQL_SERVER_DRIVER", "ODBC Driver 18 for SQL Server")
_ENCRYPT = os.environ.get("SQL_SERVER_ENCRYPT", "yes")
_TRUST_CERT = os.environ.get("SQL_SERVER_TRUST_CERT", "yes")
_TIMEOUT = int(os.environ.get("SQL_SERVER_TIMEOUT", "30"))
_DEFAULT_MAX_ROWS = int(os.environ.get("SQL_SERVER_MAX_ROWS", "200"))
_HARD_MAX_ROWS = 1000

_APP_UI_HTML_PATH = Path(__file__).with_name("ui") / "dist" / "index.html"
APP_URI = "ui://malar-sql-explorer/app.html"

# Strict read-only SQL guard
_FORBIDDEN_KEYWORDS = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|MERGE|REPLACE|"
    r"EXEC|EXECUTE|CALL|GRANT|REVOKE|DENY|BACKUP|RESTORE|DBCC|SHUTDOWN|"
    r"OPENROWSET|OPENDATASOURCE|OPENQUERY|BULK|RECONFIGURE|WRITETEXT|UPDATETEXT|"
    r"SP_CONFIGURE|XP_CMDSHELL|INTO"
    r")\b",
    re.IGNORECASE,
)
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_ ]{0,127}$")


def _strip_sql_comments_and_strings(sql: str) -> str:
    """Remove SQL comments and string literals before keyword scanning."""
    # Remove /* ... */ block comments
    cleaned = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    # Remove -- line comments
    cleaned = re.sub(r"--[^\r\n]*", " ", cleaned)
    # Remove single-quoted string literals (handling '' escape)
    cleaned = re.sub(r"N?'(?:''|[^'])*'", "''", cleaned)
    return cleaned.strip()


def validate_readonly_sql(sql: str) -> str:
    """Raise ValueError if sql is not a single strictly read-only SELECT/WITH statement."""
    if not sql or not sql.strip():
        raise ValueError("SQL query must not be empty.")
    stripped = _strip_sql_comments_and_strings(sql)
    # Allow a single trailing semicolon, disallow any internal semicolons
    no_trailing = stripped[:-1].strip() if stripped.endswith(";") else stripped
    if ";" in no_trailing:
        raise ValueError("Multiple SQL statements are forbidden in read-only mode.")
    if not re.match(r"^(SELECT|WITH)\b", no_trailing, re.IGNORECASE):
        raise ValueError("Only SELECT or WITH (CTE) read-only queries are permitted.")
    match = _FORBIDDEN_KEYWORDS.search(no_trailing)
    if match:
        raise ValueError(
            f"Forbidden SQL keyword detected in read-only mode: {match.group(1).upper()}"
        )
    return sql.strip().rstrip(";")


def _validate_identifier(name: str, label: str = "identifier") -> str:
    if not name or not _IDENT_RE.match(name):
        raise ValueError(f"Invalid SQL {label}: {name!r}")
    return name


def _build_conn_str() -> str:
    if not _HOST or not _DATABASE:
        raise RuntimeError(
            "SQL_SERVER_HOST and SQL_SERVER_DATABASE must be configured in mcp_server/.env"
        )
    return (
        f"DRIVER={{{_DRIVER}}};"
        f"SERVER={_HOST};"
        f"DATABASE={_DATABASE};"
        "Trusted_Connection=yes;"
        f"Encrypt={_ENCRYPT};"
        f"TrustServerCertificate={_TRUST_CERT};"
        "ApplicationIntent=ReadOnly;"
    )


def _get_connection() -> pyodbc.Connection:
    conn = pyodbc.connect(_build_conn_str(), timeout=_TIMEOUT, readonly=True)
    conn.timeout = _TIMEOUT
    return conn


def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"<binary {len(value)} bytes>"
    if isinstance(value, (int, float, bool, str)):
        return value
    return str(value)


def _fetch_dicts(cursor: pyodbc.Cursor, max_rows: int) -> tuple[list[str], list[dict[str, Any]], bool]:
    cols = [col[0] for col in cursor.description] if cursor.description else []
    raw_rows = cursor.fetchmany(max_rows + 1)
    truncated = len(raw_rows) > max_rows
    rows = [
        {cols[i]: _json_safe(row[i]) for i in range(len(cols))}
        for row in raw_rows[:max_rows]
    ]
    return cols, rows, truncated


mcp = MCPServer(
    name="malar-silks-sql",
    instructions=(
        "Strictly read-only SQL Server inspection server for the Malar Silks GoFrugal database. "
        "Never attempts writes, DDL, or destructive operations. "
        "Use sys.dm_db_partition_stats for row counts and always apply row caps."
    ),
    version="1.0.0",
)


@mcp.tool(
    title="Verify SQL Server Connection",
    description="Verify SQL Server connectivity, target database existence, Windows account, permissions, and size.",
)
def verify_connection() -> dict[str, Any]:
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                @@SERVERNAME AS server_name,
                CAST(SERVERPROPERTY('ProductVersion') AS NVARCHAR(50)) AS product_version,
                CAST(SERVERPROPERTY('Edition') AS NVARCHAR(100)) AS edition,
                DB_NAME() AS database_name,
                SUSER_SNAME() AS windows_login,
                USER_NAME() AS database_user,
                IS_MEMBER('db_datareader') AS is_db_reader,
                IS_MEMBER('db_owner') AS is_db_owner,
                (SELECT compatibility_level FROM sys.databases WHERE name = DB_NAME()) AS compat_level,
                (SELECT state_desc FROM sys.databases WHERE name = DB_NAME()) AS state_desc
            """
        )
        info = dict(zip([c[0] for c in cur.description], [_json_safe(v) for v in cur.fetchone()]))
        cur.execute(
            "SELECT type_desc, CAST(SUM(size) * 8.0 / 1024 AS DECIMAL(12,2)) AS size_mb "
            "FROM sys.database_files GROUP BY type_desc"
        )
        files = {r[0]: float(r[1]) for r in cur.fetchall()}
        cur.execute(
            """
            SELECT permission_name
            FROM fn_my_permissions(NULL, 'DATABASE')
            WHERE permission_name IN ('CONNECT','SELECT','VIEW DEFINITION','VIEW DATABASE STATE')
            ORDER BY permission_name
            """
        )
        perms = [r[0] for r in cur.fetchall()]
        cur.execute(
            """
            SELECT 'tables' AS k, COUNT(*) FROM sys.tables
            UNION ALL SELECT 'views', COUNT(*) FROM sys.views
            UNION ALL SELECT 'procedures', COUNT(*) FROM sys.procedures
            UNION ALL SELECT 'functions', COUNT(*) FROM sys.objects WHERE type IN ('FN','IF','TF')
            UNION ALL SELECT 'triggers', COUNT(*) FROM sys.triggers
            UNION ALL SELECT 'foreign_keys', COUNT(*) FROM sys.foreign_keys
            """
        )
        counts = {r[0]: int(r[1]) for r in cur.fetchall()}
    return {
        "connected": True,
        "read_only_enforced": True,
        "server": info,
        "files_mb": files,
        "verified_permissions": perms,
        "object_counts": counts,
    }


@mcp.tool(
    title="List Database Tables",
    description="List tables with approximate row counts from partition stats and reserved MB.",
)
def list_tables(
    name_filter: str = "",
    min_rows: int = 0,
    limit: int = 250,
) -> dict[str, Any]:
    capped_limit = max(1, min(limit, _HARD_MAX_ROWS))
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT TOP (?)
                s.name AS schema_name,
                t.name AS table_name,
                SUM(CASE WHEN ps.index_id IN (0, 1) THEN ps.row_count ELSE 0 END) AS approx_rows,
                CAST(SUM(ps.reserved_page_count) * 8.0 / 1024 AS DECIMAL(12,2)) AS reserved_mb
            FROM sys.tables t
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            LEFT JOIN sys.dm_db_partition_stats ps ON t.object_id = ps.object_id
            WHERE (? = '' OR t.name LIKE '%' + ? + '%')
            GROUP BY s.name, t.name
            HAVING SUM(CASE WHEN ps.index_id IN (0, 1) THEN ps.row_count ELSE 0 END) >= ?
            ORDER BY approx_rows DESC, t.name ASC
            """,
            (capped_limit, name_filter, name_filter, max(0, min_rows)),
        )
        _, rows, _ = _fetch_dicts(cur, capped_limit)
    return {"count": len(rows), "tables": rows}


@mcp.tool(
    title="Describe Table Schema",
    description="Inspect columns, data types, primary keys, indexes, and foreign keys for a table.",
)
def describe_table(table_name: str, schema_name: str = "dbo") -> dict[str, Any]:
    tbl = _validate_identifier(table_name, "table_name")
    sch = _validate_identifier(schema_name, "schema_name")
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                c.column_id,
                c.name AS column_name,
                ty.name AS data_type,
                c.max_length,
                c.precision,
                c.scale,
                c.is_nullable,
                c.is_identity,
                dc.definition AS default_definition
            FROM sys.columns c
            JOIN sys.types ty ON c.user_type_id = ty.user_type_id
            JOIN sys.tables t ON c.object_id = t.object_id
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            LEFT JOIN sys.default_constraints dc ON c.default_object_id = dc.object_id
            WHERE s.name = ? AND t.name = ?
            ORDER BY c.column_id
            """,
            (sch, tbl),
        )
        _, columns, _ = _fetch_dicts(cur, 1000)

        cur.execute(
            """
            SELECT i.name AS index_name, i.type_desc, i.is_primary_key, i.is_unique,
                   ic.key_ordinal, ic.is_included_column, c.name AS column_name
            FROM sys.indexes i
            JOIN sys.tables t ON i.object_id = t.object_id
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            LEFT JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id
            LEFT JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
            WHERE s.name = ? AND t.name = ? AND i.name IS NOT NULL
            ORDER BY i.is_primary_key DESC, i.is_unique DESC, i.name, ic.is_included_column, ic.key_ordinal
            """,
            (sch, tbl),
        )
        idx_map: dict[str, dict[str, Any]] = {}
        for row in cur.fetchall():
            iname, itype, is_pk, is_uq, key_ord, is_inc, cname = row
            entry = idx_map.setdefault(
                iname,
                {
                    "index_name": iname,
                    "type_desc": itype,
                    "is_primary_key": bool(is_pk),
                    "is_unique": bool(is_uq),
                    "key_columns": [],
                    "included_columns": [],
                },
            )
            if cname:
                if is_inc:
                    entry["included_columns"].append(cname)
                else:
                    entry["key_columns"].append(cname)
        indexes = list(idx_map.values())

        cur.execute(
            """
            SELECT SUM(CASE WHEN ps.index_id IN (0,1) THEN ps.row_count ELSE 0 END) AS approx_rows,
                   CAST(SUM(ps.reserved_page_count) * 8.0 / 1024 AS DECIMAL(12,2)) AS reserved_mb
            FROM sys.tables t
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            LEFT JOIN sys.dm_db_partition_stats ps ON t.object_id = ps.object_id
            WHERE s.name = ? AND t.name = ?
            """,
            (sch, tbl),
        )
        stat_row = cur.fetchone()
        stats = {
            "approx_rows": int(stat_row[0] or 0) if stat_row else 0,
            "reserved_mb": float(stat_row[1] or 0.0) if stat_row else 0.0,
        }
    return {
        "schema_name": sch,
        "table_name": tbl,
        "stats": stats,
        "column_count": len(columns),
        "columns": columns,
        "indexes": indexes,
    }


@mcp.tool(
    title="List Programmability Objects",
    description="List views, stored procedures, functions, and triggers.",
)
def list_programmability(object_type: str = "") -> dict[str, Any]:
    allowed = {"V", "P", "FN", "IF", "TF", "TR"}
    type_filter = object_type.upper().strip()
    if type_filter and type_filter not in allowed:
        raise ValueError(f"object_type must be one of {sorted(allowed)} or empty.")
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT o.type, o.type_desc, s.name AS schema_name, o.name AS object_name,
                   ISNULL(OBJECT_NAME(tr.parent_id), '') AS parent_table
            FROM sys.objects o
            JOIN sys.schemas s ON o.schema_id = s.schema_id
            LEFT JOIN sys.triggers tr ON o.object_id = tr.object_id
            WHERE o.type IN ('V','P','FN','IF','TF','TR')
              AND (? = '' OR o.type = ?)
            ORDER BY o.type_desc, o.name
            """,
            (type_filter, type_filter),
        )
        _, rows, _ = _fetch_dicts(cur, 500)
    return {"count": len(rows), "objects": rows}


@mcp.tool(
    title="Sample Table Rows",
    description="Safely preview TOP N rows from a table using NOLOCK.",
)
def sample_table(table_name: str, schema_name: str = "dbo", limit: int = 10) -> dict[str, Any]:
    tbl = _validate_identifier(table_name, "table_name")
    sch = _validate_identifier(schema_name, "schema_name")
    capped = max(1, min(limit, 50))
    sql = f"SELECT TOP ({capped}) * FROM [{sch}].[{tbl}] WITH (NOLOCK)"
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        cols, rows, truncated = _fetch_dicts(cur, capped)
    return {
        "schema_name": sch,
        "table_name": tbl,
        "columns": cols,
        "row_count": len(rows),
        "truncated": truncated,
        "rows": rows,
    }


@mcp.tool(
    title="Execute Read-Only Query",
    description="Execute a validated read-only SELECT/WITH SQL query with row limit and timeout.",
)
def query_readonly(sql: str, max_rows: int = _DEFAULT_MAX_ROWS) -> dict[str, Any]:
    validated = validate_readonly_sql(sql)
    capped = max(1, min(max_rows, _HARD_MAX_ROWS))
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SET LOCK_TIMEOUT 10000; SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;")
        cur.execute(validated)
        cols, rows, truncated = _fetch_dicts(cur, capped)
    return {
        "columns": cols,
        "row_count": len(rows),
        "truncated": truncated,
        "max_rows": capped,
        "rows": rows,
    }


# Optional MCP App UI resource (bundled single-file HTML)
@mcp.tool(
    name="open_sql_explorer",
    title="Malar Silks SQL Explorer",
    description="Open the interactive read-only SQL schema explorer for MEDAUDDBRPOS7.",
    meta={
        "ui": {"resourceUri": APP_URI},
        "com.google.antigravity/ui": {
            "entrypoints": [
                {"type": "aux_pane", "title": "SQL Explorer"},
            ]
        },
    },
)
def open_sql_explorer(name_filter: str = "") -> dict[str, Any]:
    conn_info = verify_connection()
    tbl_info = list_tables(name_filter=name_filter, limit=120)
    return {
        "connection": conn_info,
        "tables": tbl_info["tables"],
        "table_count": tbl_info["count"],
    }


@mcp.resource(
    APP_URI,
    name="Malar Silks SQL Explorer UI",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": True}},
)
def sql_explorer_html() -> str:
    if _APP_UI_HTML_PATH.exists():
        return _APP_UI_HTML_PATH.read_text(encoding="utf-8")
    return (
        "<!doctype html><html><body style='font-family:system-ui;padding:16px'>"
        "<h3>Malar Silks SQL Explorer</h3>"
        "<p>UI bundle not built yet. Run <code>npm run build</code> inside <code>mcp_server/ui</code>.</p>"
        "</body></html>"
    )


if __name__ == "__main__":
    mcp.run()
