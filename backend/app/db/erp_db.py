"""Strictly Read-Only SQL Server connector for GoFrugal business databases (multi-DB ready)."""

from __future__ import annotations

import decimal
import datetime
import re
import uuid
from contextlib import contextmanager
from typing import Any, Generator

import pyodbc
from sqlalchemy import QueuePool

from app.config import get_settings

_FORBIDDEN_RE = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|MERGE|REPLACE|"
    r"EXEC|EXECUTE|GRANT|REVOKE|DENY|BACKUP|RESTORE|DBCC|SHUTDOWN|"
    r"OPENROWSET|OPENDATASOURCE|OPENQUERY|BULK|RECONFIGURE|INTO"
    r")\b",
    re.IGNORECASE,
)


def _assert_readonly(sql: str) -> str:
    cleaned = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    cleaned = re.sub(r"--[^\r\n]*", " ", cleaned)
    cleaned = re.sub(r"N?'(?:''|[^'])*'", "''", cleaned).strip()
    no_tail = cleaned[:-1].strip() if cleaned.endswith(";") else cleaned
    if ";" in no_tail:
        raise ValueError("Multiple SQL statements are prohibited on the read-only ERP connection.")
    if not re.match(r"^(SELECT|WITH)\b", no_tail, re.IGNORECASE):
        raise ValueError("Only SELECT or WITH statements are allowed on the GoFrugal ERP database.")
    m = _FORBIDDEN_RE.search(no_tail)
    if m:
        raise ValueError(f"Prohibited SQL keyword on read-only ERP connection: {m.group(1).upper()}")
    return sql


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
        return None
    return value


class ErpPoolManager:
    """Manages one or more strictly read-only SQL Server pools (active + historical DBs)."""

    def __init__(self) -> None:
        self._pools: dict[str, QueuePool] = {}

    def _get_pool(self, source_name: str = "active") -> QueuePool:
        if source_name in self._pools:
            return self._pools[source_name]
        settings = get_settings()
        src = next((s for s in settings.erp_sources if s["name"] == source_name), None)
        if not src:
            raise ValueError(f"Unknown ERP data source: {source_name}")
        odbc_str = settings.build_odbc_str(
            src["host"], src["database"], src["driver"], src["encrypt"], src["trust_cert"], readonly=True
        )
        timeout = settings.erp_sql_timeout

        def _creator() -> pyodbc.Connection:
            conn = pyodbc.connect(odbc_str, timeout=timeout, readonly=True)
            conn.timeout = timeout
            return conn

        pool = QueuePool(_creator, pool_size=4, max_overflow=6, timeout=30, recycle=1800)
        self._pools[source_name] = pool
        return pool

    @contextmanager
    def connection(self, source_name: str = "active") -> Generator[pyodbc.Connection, None, None]:
        conn = self._get_pool(source_name).connect()
        try:
            yield conn
        finally:
            conn.close()

    def query(
        self,
        sql: str,
        params: tuple[Any, ...] | list[Any] = (),
        source_name: str = "active",
        nolock_isolation: bool = True,
        timeout: int | None = None,
    ) -> list[dict[str, Any]]:
        _assert_readonly(sql)
        settings = get_settings()
        q_timeout = timeout or settings.erp_sql_timeout
        with self.connection(source_name) as conn:
            conn.timeout = q_timeout
            cur = conn.cursor()
            if nolock_isolation:
                cur.execute("SET LOCK_TIMEOUT 15000; SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;")
            else:
                cur.execute("SET LOCK_TIMEOUT 15000; SET TRANSACTION ISOLATION LEVEL READ COMMITTED;")
            if params:
                cur.execute(sql, params)
            else:
                cur.execute(sql)
            cols = [c[0] for c in cur.description] if cur.description else []
            rows = [{cols[i]: _json_safe(r[i]) for i in range(len(cols))} for r in cur.fetchall()]
            return rows

    def query_one(
        self,
        sql: str,
        params: tuple[Any, ...] | list[Any] = (),
        source_name: str = "active",
        nolock_isolation: bool = True,
    ) -> dict[str, Any] | None:
        rows = self.query(sql, params=params, source_name=source_name, nolock_isolation=nolock_isolation)
        return rows[0] if rows else None

    def check_health(self, source_name: str = "active") -> dict[str, Any]:
        try:
            row = self.query_one(
                "SELECT DB_NAME() AS db_name, @@SERVERNAME AS server_name, "
                "CAST(SERVERPROPERTY('ProductVersion') AS NVARCHAR(40)) AS version",
                source_name=source_name,
            )
            return {"status": "online", "read_only": True, "database": row["db_name"] if row else None}
        except Exception as exc:
            return {"status": "error", "read_only": True, "error": str(exc)[:200]}


erp_db = ErpPoolManager()
