"""Server-side configuration using Pydantic Settings (never exposed to frontend)."""

from __future__ import annotations

import json
import urllib.parse
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Primary read-only GoFrugal SQL Server database
    erp_sql_host: str = r"MSI\SQLEXPRESS"
    erp_sql_database: str = "MEDAUDDBRPOS7"
    erp_sql_driver: str = "ODBC Driver 18 for SQL Server"
    erp_sql_timeout: int = 30
    erp_encrypt: str = "yes"
    erp_trust_cert: str = "yes"

    # Optional JSON list of additional historical/archive read-only DBs:
    # [{"name": "archive_2022", "host": "...", "database": "...", "label": "FY 2022 Archive"}]
    erp_extra_sources_json: str = "[]"

    # Separate application + reporting mart database (NEVER inside MEDAUDDBRPOS7)
    app_sql_host: str = r"MSI\SQLEXPRESS"
    app_sql_database: str = "MALAR_SILKS_APP"
    app_sql_driver: str = "ODBC Driver 18 for SQL Server"
    app_encrypt: str = "yes"
    app_trust_cert: str = "yes"

    # Override for isolated automated unit tests (e.g., sqlite:///...)
    app_database_url_override: str = ""

    # Security & sessions
    session_cookie_name: str = "malar_session"
    session_lifetime_minutes: int = 480
    inactivity_timeout_minutes: int = 30
    max_login_attempts: int = 5
    login_lockout_minutes: int = 15
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    environment: str = "development"

    # Peak-hours safeguard (optional manual/auto note for heavy syncs)
    cache_ttl_seconds: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def build_odbc_str(
        self, host: str, database: str, driver: str, encrypt: str, trust_cert: str, readonly: bool = False
    ) -> str:
        parts = [
            f"DRIVER={{{driver}}}",
            f"SERVER={host}",
            f"DATABASE={database}",
            "Trusted_Connection=yes",
            f"Encrypt={encrypt}",
            f"TrustServerCertificate={trust_cert}",
        ]
        if readonly:
            parts.append("ApplicationIntent=ReadOnly")
        return ";".join(parts) + ";"

    @property
    def app_sqlalchemy_url(self) -> str:
        if self.app_database_url_override:
            return self.app_database_url_override
        odbc = self.build_odbc_str(
            self.app_sql_host,
            self.app_sql_database,
            self.app_sql_driver,
            self.app_encrypt,
            self.app_trust_cert,
            readonly=False,
        )
        return f"mssql+pyodbc:///?odbc_connect={urllib.parse.quote_plus(odbc)}"

    @property
    def erp_sources(self) -> list[dict[str, Any]]:
        sources: list[dict[str, Any]] = [
            {
                "name": "active",
                "label": "Active GoFrugal DB",
                "host": self.erp_sql_host,
                "database": self.erp_sql_database,
                "driver": self.erp_sql_driver,
                "encrypt": self.erp_encrypt,
                "trust_cert": self.erp_trust_cert,
                "is_primary": True,
            }
        ]
        try:
            extras = json.loads(self.erp_extra_sources_json or "[]")
            if isinstance(extras, list):
                for item in extras:
                    if isinstance(item, dict) and item.get("database") and item.get("host"):
                        sources.append(
                            {
                                "name": item.get("name", item["database"]),
                                "label": item.get("label", item["database"]),
                                "host": item["host"],
                                "database": item["database"],
                                "driver": item.get("driver", self.erp_sql_driver),
                                "encrypt": item.get("encrypt", self.erp_encrypt),
                                "trust_cert": item.get("trust_cert", self.erp_trust_cert),
                                "is_primary": False,
                            }
                        )
        except json.JSONDecodeError:
            pass
        return sources


@lru_cache
def get_settings() -> Settings:
    return Settings()
