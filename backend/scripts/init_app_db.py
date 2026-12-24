"""Initialize the separate MALAR_SILKS_APP database, schema, indexes, roles, permissions, and defaults.

SAFETY GUARANTEE: NEVER creates, alters, or writes anything inside MEDAUDDBRPOS7.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pyodbc

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.core.permissions import DEFAULT_BRANCHES, PERMISSIONS, ROLES
from app.db.app_db import Base, SessionLocal, engine
from app.db.models import AppSetting, BranchConfig, Permission, Role, RolePermission


def ensure_app_database_exists() -> None:
    settings = get_settings()
    if settings.app_database_url_override:
        return
    if settings.app_sql_database.strip().upper() == settings.erp_sql_database.strip().upper():
        raise RuntimeError(
            "SAFETY ABORT: APP_SQL_DATABASE must NOT match ERP_SQL_DATABASE (MEDAUDDBRPOS7)!"
        )
    master_conn_str = settings.build_odbc_str(
        settings.app_sql_host, "master", settings.app_sql_driver, settings.app_encrypt, settings.app_trust_cert
    )
    db_name = settings.app_sql_database
    with pyodbc.connect(master_conn_str, autocommit=True, timeout=15) as conn:
        cur = conn.cursor()
        cur.execute("SELECT database_id FROM sys.databases WHERE name = ?", (db_name,))
        if not cur.fetchone():
            print(f"Creating separate application database [{db_name}] on {settings.app_sql_host}...")
            cur.execute(f"CREATE DATABASE [{db_name}]")
            print(f"Created [{db_name}] successfully.")
        else:
            print(f"Application database [{db_name}] already exists.")


def seed_defaults() -> None:
    with SessionLocal() as db:
        # Permissions
        perm_map: dict[str, Permission] = {}
        for code, module, name, desc in PERMISSIONS:
            p = db.query(Permission).filter(Permission.code == code).first()
            if not p:
                p = Permission(code=code, module=module, name=name, description=desc)
                db.add(p)
                db.flush()
            perm_map[code] = p

        # Roles & mappings
        for code, name, desc, perm_codes in ROLES:
            role = db.query(Role).filter(Role.code == code).first()
            if not role:
                role = Role(code=code, name=name, description=desc, is_system=True)
                db.add(role)
                db.flush()
            existing = {rp.permission_id for rp in role.permissions}
            for pc in perm_codes:
                p = perm_map[pc]
                if p.id not in existing:
                    db.add(RolePermission(role_id=role.id, permission_id=p.id))

        # Branches
        for b in DEFAULT_BRANCHES:
            exists = db.query(BranchConfig).filter(BranchConfig.branch_code == b["branch_code"]).first()
            if not exists:
                db.add(BranchConfig(**b))

        # Default Settings
        defaults = [
            (
                "business_info",
                "business",
                {
                    "legal_name": "Malar Silks",
                    "tagline": "Heritage Silks · Apparel · Matching Centre",
                    "address": "Erode, Tamil Nadu, India",
                    "phone": "",
                    "email": "",
                    "gstin": "33XXXXX0000X1Z5",
                    "currency": "INR",
                    "financial_year_start_month": 4,
                },
                "Company profile displayed across portal and duplicate bills",
            ),
            (
                "session_policy",
                "security",
                {
                    "inactivity_timeout_minutes": 30,
                    "session_lifetime_minutes": 480,
                    "max_login_attempts": 5,
                    "login_lockout_minutes": 15,
                },
                "Session expiry, inactivity logout, and brute-force lockout rules",
            ),
            (
                "bill_template",
                "billing",
                {
                    "header_title": "MALAR SILKS",
                    "sub_header": "DUPLICATE COPY — INTERNAL MANAGEMENT RECORD",
                    "footer_note": (
                        "This is a computer-generated duplicate copy reproduced from archived transaction "
                        "records for internal reference. It is not a replacement for the original tax invoice."
                    ),
                    "show_gst_breakdown": True,
                    "show_customer_address": True,
                    "paper_size": "A4",
                },
                "Custom Malar Silks duplicate bill A4 print & PDF preferences",
            ),
            (
                "report_preferences",
                "reporting",
                {
                    "default_date_window_days": 30,
                    "peak_hours_warning": "10:30–14:00 and 17:00–21:00 IST",
                    "enable_inr_lakhs_crores": True,
                },
                "Default dashboard and reporting preferences",
            ),
        ]
        for key, cat, val, desc in defaults:
            if not db.query(AppSetting).filter(AppSetting.key == key).first():
                db.add(AppSetting(key=key, category=cat, value_json=json.dumps(val), description=desc, updated_by="system"))

        db.commit()
    print("Seeded roles, permissions, branch configs, and default settings.")


def main() -> None:
    ensure_app_database_exists()
    print("Creating application & reporting mart tables (SQLAlchemy metadata)...")
    Base.metadata.create_all(bind=engine)
    seed_defaults()
    print("MALAR_SILKS_APP initialization complete.")


if __name__ == "__main__":
    main()
