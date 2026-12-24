"""Full 13-step live End-to-End workflow test against running FastAPI + Next.js + real SQL Server."""

from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.security import hash_password
from app.db.app_db import SessionLocal
from app.db.models import AuditLog, Role, User, UserBranchAccess, UserSession

BASE = "http://127.0.0.1:3000"  # Tests Next.js -> FastAPI reverse proxy end-to-end!


def main() -> None:
    sa_pass = f"E2e!{secrets.token_urlsafe(12)}9A"
    mgr_pass = f"Mgr!{secrets.token_urlsafe(12)}9A"

    # Bootstrap temporary E2E Super Admin directly in MALAR_SILKS_APP (not MEDAUDDBRPOS7!)
    with SessionLocal() as db:
        sa_role = db.query(Role).filter(Role.code == "SUPER_ADMIN").first()
        for uname in ("e2e_super", "e2e_branch_mgr"):
            old = db.query(User).filter(User.username == uname).first()
            if old:
                db.delete(old)
        db.commit()
        sa_user = User(
            username="e2e_super",
            email="e2e_super@malarsilks.local",
            full_name="E2E Super Admin",
            password_hash=hash_password(sa_pass),
            role_id=sa_role.id,
            is_active=True,
            all_branches=True,
        )
        db.add(sa_user)
        db.commit()

    created_mgr_id = None
    try:
        # 0. Health through Next.js proxy
        r = httpx.get(f"{BASE}/api/health", timeout=20)
        assert r.status_code == 200, r.text
        h = r.json()
        assert h["status"] == "ok" and h["erp_source"]["read_only"] is True
        print("Step 0  Health OK:", h["freshness"]["source_max_date"])

        # 1. Login as Super Admin
        sa = httpx.Client(base_url=BASE, timeout=30)
        r = sa.post("/api/auth/login", json={"identifier": "e2e_super", "password": sa_pass})
        assert r.status_code == 200, r.text
        sa_csrf = r.json()["csrf_token"]
        print("Step 1  Super Admin login OK")

        # 2. Open dashboard (ALL showrooms)
        d_all = sa.get("/api/dashboard?branch=ALL")
        assert d_all.status_code == 200, d_all.text
        all_fy = d_all.json()["kpis"]["financial_year"]["sales"]
        assert all_fy > 10_000_000
        print(f"Step 2  Dashboard ALL OK (FY sales: Rs.{all_fy:,.0f})")

        # 3. Filter sales by branch (MATCHING vs SILKS)
        d_silks = sa.get("/api/dashboard?branch=SILKS").json()
        d_match = sa.get("/api/dashboard?branch=MATCHING").json()
        assert d_silks["kpis"]["financial_year"]["sales"] > d_match["kpis"]["financial_year"]["sales"]
        print(f"Step 3  Branch filter OK (Silks: Rs.{d_silks['kpis']['financial_year']['sales']:,.0f}, Matching: Rs.{d_match['kpis']['financial_year']['sales']:,.0f})")

        # 4. Open sales report & comparisons
        s_fy = sa.get("/api/sales?granularity=fy&date_from=2022-04-01&date_to=2025-06-09")
        assert s_fy.status_code == 200 and len(s_fy.json()["series"]) >= 4
        cmp_r = sa.get("/api/comparisons?mode=fy")
        assert cmp_r.status_code == 200 and len(cmp_r.json()["fy_matrix"]) >= 4
        inv_r = sa.get("/api/inventory?page=1&page_size=10")
        assert inv_r.status_code == 200 and inv_r.json()["total"] > 0
        tr_r = sa.get("/api/inventory/transfers")
        assert tr_r.status_code == 200 and len(tr_r.json()["transfers"]) > 0
        cust_r = sa.get("/api/customers?segment=REPEAT&page=1&page_size=10")
        assert cust_r.status_code == 200 and cust_r.json()["total"] > 1000
        print("Step 4  Sales, Comparisons, Inventory, Transfers, Customers OK")

        # 5. Drill down into a transaction from dashboard recent transactions
        recent = d_all.json()["recent_transactions"]
        assert len(recent) > 0
        sample_bill_no = recent[0]["bill_no"]
        print(f"Step 5  Drill-down bill chosen from dashboard: #{sample_bill_no}")

        # 6. Retrieve bill via Bills search & detail
        b_search = sa.get(f"/api/bills?bill_no={sample_bill_no}")
        assert b_search.status_code == 200 and b_search.json()["total"] >= 1
        b_det = sa.get(f"/api/bills/{sample_bill_no}")
        assert b_det.status_code == 200 and b_det.json()["header"]["bill_no"] == sample_bill_no
        print(f"Step 6  Bill retrieved OK ({len(b_det.json()['items'])} lines)")

        # 7. Generate duplicate bill PDF
        pdf = sa.get(f"/api/bills/{sample_bill_no}/pdf")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
        print(f"Step 7  Duplicate Bill PDF generated OK ({len(pdf.content):,} bytes)")

        # 8. Export sales report (CSV + Excel)
        csv_exp = sa.get("/api/sales/export?fmt=csv&granularity=fy&date_from=2022-04-01&date_to=2025-06-09")
        xlsx_exp = sa.get("/api/sales/export?fmt=xlsx&granularity=fy&date_from=2022-04-01&date_to=2025-06-09")
        assert csv_exp.status_code == 200 and b"FY 2024-25" in csv_exp.content
        assert xlsx_exp.status_code == 200 and xlsx_exp.content[:2] == b"PK"
        print("Step 8  CSV & Excel exports OK")

        # 9-10. Create user & assign BRANCH_MANAGER role scoped strictly to MATCHING
        cu = sa.post(
            "/api/users",
            headers={"X-CSRF-Token": sa_csrf},
            json={
                "username": "e2e_branch_mgr",
                "email": "e2e_mgr@malarsilks.local",
                "full_name": "E2E Matching Manager",
                "password": mgr_pass,
                "role_code": "BRANCH_MANAGER",
                "all_branches": False,
                "branch_codes": ["MATCHING"],
            },
        )
        assert cu.status_code == 201, cu.text
        created_mgr_id = cu.json()["id"]
        print(f"Step 9-10 Created Branch Manager id={created_mgr_id} scoped to MATCHING OK")

        # 11-12. Login as that user & verify backend-enforced permissions
        mgr = httpx.Client(base_url=BASE, timeout=30)
        mr = mgr.post("/api/auth/login", json={"identifier": "e2e_branch_mgr", "password": mgr_pass})
        assert mr.status_code == 200
        assert mgr.get("/api/dashboard?branch=MATCHING").status_code == 200
        assert mgr.get("/api/dashboard?branch=SILKS").status_code == 403
        assert mgr.get("/api/users").status_code == 403
        assert mgr.get("/api/audit-logs").status_code == 403
        assert mgr.get("/api/settings").status_code == 403
        assert mgr.get("/api/sales/export?fmt=csv").status_code == 403
        print("Step 11-12 Branch Manager login & RBAC/branch enforcement OK")

        # 13. Review audit logs as Super Admin
        logs = sa.get("/api/audit-logs?page=1&page_size=25").json()
        actions = {l["action"] for l in logs["logs"]}
        for expected in ("LOGIN_SUCCESS", "BILL_RETRIEVED", "DUPLICATE_BILL_PRINTED", "REPORT_EXPORTED", "USER_CREATED"):
            assert expected in actions, f"Missing audit action {expected}; got {actions}"
        print("Step 13 Audit logs verified OK:", sorted(actions))

        print("\nALL 13 LIVE END-TO-END STEPS PASSED 100%!")
    finally:
        # Clean up ephemeral E2E users so no test accounts remain
        with SessionLocal() as db:
            for uname in ("e2e_branch_mgr", "e2e_super"):
                u = db.query(User).filter(User.username == uname).first()
                if u:
                    db.query(UserSession).filter(UserSession.user_id == u.id).delete()
                    db.query(UserBranchAccess).filter(UserBranchAccess.user_id == u.id).delete()
                    db.delete(u)
            db.commit()


if __name__ == "__main__":
    main()
