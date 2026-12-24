"""Real SQL Server integration tests against MEDAUDDBRPOS7 (strictly read-only) and MALAR_SILKS_APP."""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "mcp_server"))

from app.db.app_db import SessionLocal
from app.db.erp_db import erp_db
from app.db.models import RptCustomerStats, RptDailySales
from app.services.analytics import get_dashboard_summary, get_fy_matrix
from app.services.bills import generate_duplicate_bill_pdf, get_bill_detail, search_bills
from app.services.customers import list_customers
from app.services.inventory import get_inventory_overview
import sql_mcp_server as mcp_srv


def test_mcp_verify_connection():
    info = mcp_srv.verify_connection()
    assert info["connected"] is True
    assert info["read_only_enforced"] is True
    assert info["server"]["database_name"] == "MEDAUDDBRPOS7"
    assert info["object_counts"]["tables"] >= 190


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM med_bill_hdr",
        "UPDATE med_location SET ml_name = 'X'",
        "DROP TABLE med_bill_hdr",
        "INSERT INTO med_location VALUES (99)",
        "SELECT 1; DROP TABLE foo",
        "SELECT * INTO tmp_x FROM med_location",
        "EXEC sp_who2",
    ],
)
def test_readonly_guards_block_mutations(sql: str):
    with pytest.raises(ValueError):
        erp_db.query(sql)
    with pytest.raises(ValueError):
        mcp_srv.query_readonly(sql)


def test_fy_totals_reconcile_between_erp_and_mart():
    erp_rows = erp_db.query(
        """
        SELECT
            CASE WHEN MONTH(MBH_BILL_DATE) >= 4
                 THEN 'FY ' + CAST(YEAR(MBH_BILL_DATE) AS VARCHAR(4)) + '-' + RIGHT(CAST(YEAR(MBH_BILL_DATE)+1 AS VARCHAR(4)),2)
                 ELSE 'FY ' + CAST(YEAR(MBH_BILL_DATE)-1 AS VARCHAR(4)) + '-' + RIGHT(CAST(YEAR(MBH_BILL_DATE) AS VARCHAR(4)),2)
            END AS fy,
            COUNT(*) AS bills,
            SUM(ISNULL(MBH_BILL_AMOUNT, 0)) AS sales
        FROM dbo.med_bill_hdr WITH (NOLOCK)
        WHERE OPERATION = 'New' AND MBH_BILL_DATE >= '2022-04-01'
        GROUP BY
            CASE WHEN MONTH(MBH_BILL_DATE) >= 4
                 THEN 'FY ' + CAST(YEAR(MBH_BILL_DATE) AS VARCHAR(4)) + '-' + RIGHT(CAST(YEAR(MBH_BILL_DATE)+1 AS VARCHAR(4)),2)
                 ELSE 'FY ' + CAST(YEAR(MBH_BILL_DATE)-1 AS VARCHAR(4)) + '-' + RIGHT(CAST(YEAR(MBH_BILL_DATE) AS VARCHAR(4)),2)
            END
        ORDER BY fy
        """
    )
    erp_map = {r["fy"]: (int(r["bills"]), float(r["sales"])) for r in erp_rows}

    with SessionLocal() as db:
        all_locs = [0, 1, 2, 3, 4, 5, 6, 7, 8]
        mart = get_fy_matrix(db, all_locs)
        mart_map = {r["fy"]: (int(r["bills"]), float(r["sales"])) for r in mart}

    for fy, (e_bills, e_sales) in erp_map.items():
        assert fy in mart_map, f"Missing {fy} in reporting mart"
        m_bills, m_sales = mart_map[fy]
        assert m_bills == e_bills, f"{fy} bill mismatch: mart={m_bills} vs erp={e_bills}"
        assert abs(m_sales - e_sales) < 1.0, f"{fy} sales mismatch: mart={m_sales} vs erp={e_sales}"


def test_dashboard_real_data():
    with SessionLocal() as db:
        data = get_dashboard_summary(db, [1, 3, 4, 5])
        assert data["empty"] is False
        assert data["freshness"]["source_max_date"] == "2025-06-09"
        assert data["kpis"]["financial_year"]["sales"] > 0
        assert len(data["trend"]) > 0
        assert len(data["by_branch"]) >= 2
        assert len(data["top_products"]) > 0


def test_inventory_and_customers_real_data():
    with SessionLocal() as db:
        inv = get_inventory_overview(db, [1, 3, 4, 5], page=1, page_size=10)
        assert inv["total"] > 0
        assert inv["summary"]["mrc_header_total"] > 1e8

        cust = list_customers(db, [1, 3, 4, 5], segment="REPEAT", page=1, page_size=10)
        assert cust["total"] > 1000
        assert cust["summary"]["total_customers"] > 100000
        assert db.query(RptCustomerStats).count() >= 250000
        assert db.query(RptDailySales).count() >= 5000


def test_live_bill_retrieval_and_duplicate_pdf():
    with SessionLocal() as db:
        res = search_bills(db, [1, 3, 4, 5], bill_no="1257632424")
        assert res["total"] >= 1
        detail = get_bill_detail(db, 1257632424, [1, 3, 4, 5])
        assert detail is not None
        assert detail["header"]["bill_no"] == 1257632424
        assert len(detail["items"]) == 3
        pdf = generate_duplicate_bill_pdf(detail, generated_by="integration_test")
        assert pdf.startswith(b"%PDF")
        assert len(pdf) > 1500
