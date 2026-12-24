"""Unit, authentication, RBAC, branch-isolation, CSRF, and audit hash-chain tests (live HTTP TestClient)."""

from __future__ import annotations

import hashlib
import os
import sys
import tempfile
from pathlib import Path

import pytest

# Use isolated temp SQLite app DB so unit tests never pollute MALAR_SILKS_APP user tables
_TMP_DB = Path(tempfile.gettempdir()) / "malar_silks_unit_test.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()
os.environ["APP_DATABASE_URL_OVERRIDE"] = f"sqlite:///{_TMP_DB.as_posix()}"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient

from app.core.permissions import DEFAULT_BRANCHES, PERMISSIONS, ROLES
from app.core.security import hash_password, validate_password_strength, verify_password
from app.db.app_db import Base, SessionLocal, engine
from app.db.models import AuditLog, BranchConfig, Permission, Role, RolePermission, User, UserBranchAccess
from app.main import app
from app.services.analytics import indian_fy_label, safe_pct_change
import datetime as dt


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        perm_map = {}
        for code, mod, name, desc in PERMISSIONS:
            p = Permission(code=code, module=mod, name=name, description=desc)
            db.add(p)
            db.flush()
            perm_map[code] = p
        for code, name, desc, pcodes in ROLES:
            r = Role(code=code, name=name, description=desc, is_system=True)
            db.add(r)
            db.flush()
            for pc in pcodes:
                db.add(RolePermission(role_id=r.id, permission_id=perm_map[pc].id))
        for b in DEFAULT_BRANCHES:
            db.add(BranchConfig(**b))

        sa_role = db.query(Role).filter(Role.code == "SUPER_ADMIN").first()
        bm_role = db.query(Role).filter(Role.code == "BRANCH_MANAGER").first()
        st_role = db.query(Role).filter(Role.code == "STAFF").first()

        db.add(
            User(
                username="supertest",
                email="supertest@malarsilks.local",
                full_name="Super Test",
                password_hash=hash_password("StrongPass!2026#"),
                role_id=sa_role.id,
                is_active=True,
                all_branches=True,
            )
        )
        bm = User(
            username="mgr_matching",
            email="mgr@malarsilks.local",
            full_name="Matching Manager",
            password_hash=hash_password("StrongPass!2026#"),
            role_id=bm_role.id,
            is_active=True,
            all_branches=False,
        )
        db.add(bm)
        db.flush()
        db.add(UserBranchAccess(user_id=bm.id, branch_code="MATCHING"))

        st = User(
            username="staff1",
            email="staff1@malarsilks.local",
            full_name="Staff One",
            password_hash=hash_password("StrongPass!2026#"),
            role_id=st_role.id,
            is_active=True,
            all_branches=False,
        )
        db.add(st)
        db.flush()
        db.add(UserBranchAccess(user_id=st.id, branch_code="SILKS"))
        db.commit()
    yield
    engine.dispose()
    if _TMP_DB.exists():
        _TMP_DB.unlink()


def test_argon2id_and_password_policy():
    h = hash_password("SecureMalar!99")
    assert h.startswith("$argon2id$")
    assert verify_password("SecureMalar!99", h) is True
    assert verify_password("wrong", h) is False
    assert validate_password_strength("weak")[0] is False
    assert validate_password_strength("StrongPass!2026#")[0] is True


def test_indian_fy_and_zero_baseline_math():
    assert indian_fy_label(dt.date(2024, 4, 1)) == "FY 2024-25"
    assert indian_fy_label(dt.date(2025, 3, 31)) == "FY 2024-25"
    assert indian_fy_label(dt.date(2025, 4, 1)) == "FY 2025-26"
    assert safe_pct_change(100, 0) is None
    assert safe_pct_change(120, 100) == 20.0
    assert safe_pct_change(80, 100) == -20.0


def test_unauthenticated_blocked():
    client = TestClient(app)
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/users").status_code == 401
    assert client.get("/api/audit-logs").status_code == 401


def test_auth_login_rbac_branch_scope_and_csrf():
    # Super Admin flow
    sa = TestClient(app)
    assert sa.post("/api/auth/login", json={"identifier": "supertest", "password": "wrong"}).status_code == 401
    r = sa.post("/api/auth/login", json={"identifier": "supertest", "password": "StrongPass!2026#"})
    assert r.status_code == 200
    csrf = r.json()["csrf_token"]

    # CSRF enforced on state-changing cookie requests
    no_csrf = sa.post("/api/users", json={})
    assert no_csrf.status_code == 403

    # Super Admin can list users & audit logs
    assert sa.get("/api/users").status_code == 200
    logs = sa.get("/api/audit-logs").json()
    assert logs["total"] >= 2

    # Verify SHA-256 hash chain integrity
    with SessionLocal() as db:
        rows = db.query(AuditLog).order_by(AuditLog.id).all()
        assert len(rows) >= 2
        for i in range(1, len(rows)):
            assert rows[i].prev_hash == rows[i - 1].entry_hash

    # Create user via CSRF-protected POST
    cu = sa.post(
        "/api/users",
        headers={"X-CSRF-Token": csrf},
        json={
            "username": "new_analyst",
            "email": "analyst@malarsilks.local",
            "full_name": "New Analyst",
            "password": "StrongPass!2026#",
            "role_code": "STAFF",
            "all_branches": False,
            "branch_codes": ["SILKS"],
        },
    )
    assert cu.status_code == 201

    # Logout revokes session
    assert sa.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
    assert sa.get("/api/auth/me").status_code == 401

    # Branch Manager scoped to MATCHING cannot access SILKS or users/audit
    bm = TestClient(app)
    r_bm = bm.post("/api/auth/login", json={"identifier": "mgr_matching", "password": "StrongPass!2026#"})
    assert r_bm.status_code == 200
    assert bm.get("/api/users").status_code == 403
    assert bm.get("/api/audit-logs").status_code == 403
    assert bm.get("/api/dashboard?branch=SILKS").status_code == 403
    assert bm.get("/api/sales/export?fmt=csv").status_code == 403

    # Staff cannot view sales, inventory, customers, or users
    st = TestClient(app)
    st.post("/api/auth/login", json={"identifier": "staff1", "password": "StrongPass!2026#"})
    assert st.get("/api/sales").status_code == 403
    assert st.get("/api/inventory").status_code == 403
    assert st.get("/api/customers").status_code == 403
    assert st.get("/api/users").status_code == 403


def test_account_lockout_throttling():
    client = TestClient(app)
    with SessionLocal() as db:
        sa_role = db.query(Role).filter(Role.code == "STAFF").first()
        db.add(
            User(
                username="lockme",
                email="lockme@malarsilks.local",
                full_name="Lock Test",
                password_hash=hash_password("StrongPass!2026#"),
                role_id=sa_role.id,
                is_active=True,
            )
        )
        db.commit()

    for _ in range(5):
        resp = client.post("/api/auth/login", json={"identifier": "lockme", "password": "WrongPassword!"})
        assert resp.status_code == 401
    # 6th attempt must be locked (423)
    locked = client.post("/api/auth/login", json={"identifier": "lockme", "password": "StrongPass!2026#"})
    assert locked.status_code == 423
