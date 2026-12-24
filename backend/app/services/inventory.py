"""Inventory service: transaction-derived movement, purchases, transfers, fast/slow movers, physical audit."""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.db.erp_db import erp_db
from app.db.models import RptDailyPurchases, RptDailyTransfers, RptItemMovement

LOCATION_NAMES = {
    0: "Unspecified",
    1: "STORE (Main Showroom)",
    2: "Ashtalakshmi Godown",
    3: "First Floor MCP",
    4: "Ground Floor MCP",
    5: "Thulasi Malar",
    6: "Diwali",
    7: "Shri",
    8: "Hari Vallabi Godown",
}


def get_inventory_overview(
    db: Session,
    locaids: list[int],
    search: str = "",
    velocity: str = "ALL",
    item_group: str = "ALL",
    sort_by: str = "sold_amt",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    q = db.query(RptItemMovement)
    if locaids:
        q = q.filter(RptItemMovement.locaid.in_(locaids))
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(or_(RptItemMovement.item_name.ilike(like), RptItemMovement.item_group.ilike(like)))
    if velocity and velocity.upper() != "ALL":
        q = q.filter(RptItemMovement.velocity_class == velocity.upper())
    if item_group and item_group != "ALL":
        q = q.filter(RptItemMovement.item_group == item_group)

    total = q.count()

    sort_col_map = {
        "item_name": RptItemMovement.item_name,
        "sold_amt": RptItemMovement.sold_amt,
        "sold_qty": RptItemMovement.sold_qty,
        "purchased_qty": RptItemMovement.purchased_qty,
        "net_flow_qty": RptItemMovement.net_flow_qty,
        "avg_monthly_sales_qty": RptItemMovement.avg_monthly_sales_qty,
    }
    col = sort_col_map.get(sort_by, RptItemMovement.sold_amt)
    q = q.order_by(col.asc() if sort_dir.lower() == "asc" else col.desc())
    rows = q.offset((page - 1) * page_size).limit(page_size).all()

    # Velocity distribution
    vel_q = db.query(RptItemMovement.velocity_class, func.count(RptItemMovement.id))
    if locaids:
        vel_q = vel_q.filter(RptItemMovement.locaid.in_(locaids))
    vel_counts = {k: int(v) for k, v in vel_q.group_by(RptItemMovement.velocity_class).all()}

    # Totals
    tot_q = db.query(
        func.coalesce(func.sum(RptItemMovement.purchased_qty), 0.0),
        func.coalesce(func.sum(RptItemMovement.purchased_amt), 0.0),
        func.coalesce(func.sum(RptItemMovement.sold_qty), 0.0),
        func.coalesce(func.sum(RptItemMovement.sold_amt), 0.0),
        func.coalesce(func.sum(RptItemMovement.sales_ret_qty), 0.0),
        func.coalesce(func.sum(RptItemMovement.purchase_ret_qty), 0.0),
    )
    if locaids:
        tot_q = tot_q.filter(RptItemMovement.locaid.in_(locaids))
    t = tot_q.first()

    # Purchases & PR totals from daily tables (all locations since godown receives purchases)
    mrc_total = db.query(func.coalesce(func.sum(RptDailyPurchases.total_amount), 0.0), func.coalesce(func.sum(RptDailyPurchases.doc_count), 0)).filter(RptDailyPurchases.doc_type == "MRC").first()
    pr_total = db.query(func.coalesce(func.sum(RptDailyPurchases.total_amount), 0.0), func.coalesce(func.sum(RptDailyPurchases.doc_count), 0)).filter(RptDailyPurchases.doc_type == "PR").first()

    return {
        "disclaimer": (
            "GoFrugal Med_item_Hdr.MIH_ITEM_TOT_STOCK is 0 for all 113 items in the audit DB snapshot. "
            "Stock values below are reconstructed strictly from verified inward/outward transaction flows "
            "(Purchases − Purchase Returns − Sales + Sales Returns) and are NOT physical shelf counts."
        ),
        "summary": {
            "total_purchased_qty": round(float(t[0] or 0.0), 2),
            "total_purchased_amt_lines": round(float(t[1] or 0.0), 2),
            "total_sold_qty": round(float(t[2] or 0.0), 2),
            "total_sold_amt": round(float(t[3] or 0.0), 2),
            "total_sales_ret_qty": round(float(t[4] or 0.0), 2),
            "total_pur_ret_qty": round(float(t[5] or 0.0), 2),
            "mrc_header_total": round(float(mrc_total[0] or 0.0), 2),
            "mrc_header_docs": int(mrc_total[1] or 0),
            "pr_header_total": round(float(pr_total[0] or 0.0), 2),
            "pr_header_docs": int(pr_total[1] or 0),
            "velocity_counts": vel_counts,
        },
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": r.id,
                "item_code": r.item_code,
                "item_name": r.item_name,
                "item_group": r.item_group,
                "locaid": r.locaid,
                "location_name": LOCATION_NAMES.get(r.locaid, f"Location {r.locaid}"),
                "division_code": r.division_code,
                "purchased_qty": round(r.purchased_qty, 2),
                "purchased_amt": round(r.purchased_amt, 2),
                "purchase_ret_qty": round(r.purchase_ret_qty, 2),
                "sold_qty": round(r.sold_qty, 2),
                "sold_amt": round(r.sold_amt, 2),
                "sales_ret_qty": round(r.sales_ret_qty, 2),
                "net_flow_qty": round(r.net_flow_qty, 2),
                "avg_monthly_sales_qty": round(r.avg_monthly_sales_qty, 2),
                "last_sold_month": r.last_sold_month,
                "velocity_class": r.velocity_class,
            }
            for r in rows
        ],
    }


def get_transfer_summary(db: Session, limit: int = 30) -> dict[str, Any]:
    rows = (
        db.query(
            RptDailyTransfers.prefix,
            RptDailyTransfers.from_locaid,
            RptDailyTransfers.to_locaid,
            func.coalesce(func.sum(RptDailyTransfers.doc_count), 0),
            func.coalesce(func.sum(RptDailyTransfers.total_qty), 0.0),
            func.coalesce(func.sum(RptDailyTransfers.total_amount), 0.0),
            func.min(RptDailyTransfers.transfer_date),
            func.max(RptDailyTransfers.transfer_date),
        )
        .group_by(RptDailyTransfers.prefix, RptDailyTransfers.from_locaid, RptDailyTransfers.to_locaid)
        .order_by(func.sum(RptDailyTransfers.doc_count).desc())
        .limit(limit)
        .all()
    )
    return {
        "transfers": [
            {
                "prefix": pfx,
                "from_locaid": fl,
                "from_name": LOCATION_NAMES.get(fl, f"Location {fl}"),
                "to_locaid": tl,
                "to_name": LOCATION_NAMES.get(tl, f"Location {tl}"),
                "doc_count": int(cnt),
                "total_qty": round(float(q), 2),
                "total_amount": round(float(amt), 2),
                "min_date": mn.isoformat() if mn else None,
                "max_date": mx.isoformat() if mx else None,
                "anomaly_note": "High valuation outlier in audit DB" if float(amt) > 1_000_000_000 else None,
            }
            for pfx, fl, tl, cnt, q, amt, mn, mx in rows
        ],
        "physical_audits": _get_recent_physical_audits(),
    }


def _get_recent_physical_audits() -> list[dict[str, Any]]:
    try:
        return erp_db.query(
            """
            SELECT TOP 15
                PHY_PK AS audit_id,
                CONVERT(VARCHAR(19), PHY_DATE, 120) AS audit_date,
                PHY_EMP_ID AS emp_id,
                PHY_COMPID AS comp_id
            FROM dbo.PhysicalInv_Head WITH (NOLOCK)
            ORDER BY PHY_DATE DESC
            """
        )
    except Exception:
        return []
