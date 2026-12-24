"""Customer Management & Repeat Buyer Analytics service."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.db.erp_db import erp_db
from app.db.models import RptCustomerStats


def list_customers(
    db: Session,
    locaids: list[int],
    search: str = "",
    segment: str = "ALL",  # ALL | REPEAT | SINGLE | WALKIN
    sort_by: str = "total_spend",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    q = db.query(RptCustomerStats)
    if locaids:
        q = q.filter(or_(RptCustomerStats.primary_locaid.in_(locaids), RptCustomerStats.primary_locaid.is_(None)))
    if search.strip():
        s = search.strip()
        like = f"%{s}%"
        if s.isdigit():
            q = q.filter(
                or_(
                    RptCustomerStats.cust_code == int(s),
                    RptCustomerStats.phone.ilike(like),
                    RptCustomerStats.cust_name.ilike(like),
                )
            )
        else:
            q = q.filter(
                or_(
                    RptCustomerStats.cust_name.ilike(like),
                    RptCustomerStats.phone.ilike(like),
                    RptCustomerStats.city.ilike(like),
                )
            )
    seg = segment.upper()
    if seg == "REPEAT":
        q = q.filter(RptCustomerStats.is_repeat == True)  # noqa: E712
    elif seg == "SINGLE":
        q = q.filter(RptCustomerStats.total_bills == 1, RptCustomerStats.is_walkin == False)  # noqa: E712
    elif seg == "WALKIN":
        q = q.filter(RptCustomerStats.is_walkin == True)  # noqa: E712
    elif seg == "NAMED":
        q = q.filter(RptCustomerStats.is_walkin == False)  # noqa: E712

    total = q.count()
    sort_map = {
        "total_spend": RptCustomerStats.total_spend,
        "total_bills": RptCustomerStats.total_bills,
        "avg_bill_value": RptCustomerStats.avg_bill_value,
        "last_bill_date": RptCustomerStats.last_bill_date,
        "cust_name": RptCustomerStats.cust_name,
    }
    col = sort_map.get(sort_by, RptCustomerStats.total_spend)
    q = q.order_by(col.asc() if sort_dir.lower() == "asc" else col.desc())
    rows = q.offset((page - 1) * page_size).limit(page_size).all()

    # Summary KPIs (fast indexed aggregates)
    base_sum = db.query(
        func.count(RptCustomerStats.cust_code),
        func.coalesce(func.sum(RptCustomerStats.total_spend), 0.0),
        func.coalesce(func.sum(RptCustomerStats.total_bills), 0),
    )
    if locaids:
        base_sum = base_sum.filter(RptCustomerStats.primary_locaid.in_(locaids))
    tot_cust, tot_spend, tot_bills = base_sum.first()

    rep_q = db.query(func.count(RptCustomerStats.cust_code)).filter(RptCustomerStats.is_repeat == True)  # noqa: E712
    if locaids:
        rep_q = rep_q.filter(RptCustomerStats.primary_locaid.in_(locaids))
    repeat_cnt = rep_q.scalar() or 0

    return {
        "summary": {
            "total_customers": int(tot_cust or 0),
            "repeat_customers": int(repeat_cnt),
            "repeat_rate_pct": round((repeat_cnt / tot_cust) * 100.0, 2) if tot_cust else 0.0,
            "total_spend": round(float(tot_spend or 0.0), 2),
            "total_bills": int(tot_bills or 0),
            "avg_customer_spend": round(float(tot_spend) / int(tot_cust), 2) if tot_cust else 0.0,
        },
        "total": total,
        "page": page,
        "page_size": page_size,
        "customers": [
            {
                "cust_code": c.cust_code,
                "cust_name": c.cust_name,
                "phone": c.phone,
                "city": c.city,
                "email": c.email,
                "total_bills": c.total_bills,
                "total_spend": round(c.total_spend, 2),
                "avg_bill_value": round(c.avg_bill_value, 2),
                "first_bill_date": c.first_bill_date.isoformat() if c.first_bill_date else None,
                "last_bill_date": c.last_bill_date.isoformat() if c.last_bill_date else None,
                "primary_division": c.primary_division,
                "is_repeat": c.is_repeat,
                "is_walkin": c.is_walkin,
            }
            for c in rows
        ],
    }


def get_customer_detail(db: Session, cust_code: int, locaids: list[int]) -> dict[str, Any] | None:
    c = db.query(RptCustomerStats).filter(RptCustomerStats.cust_code == cust_code).first()
    if not c:
        return None
    if not locaids:
        bills = []
    else:
        ph = ",".join("?" for _ in locaids)
        bills = erp_db.query(
            f"""
            SELECT TOP 50
                MBH_BILL_NO AS bill_no,
                Mbh_pbill_no2 AS printed_no,
                CONVERT(VARCHAR(10), MBH_BILL_DATE, 120) AS bill_date,
                CONVERT(VARCHAR(19), mbh_Bill_Time, 120) AS bill_time,
                ISNULL(mbh_locaid, 0) AS locaid,
                ISNULL(MBH_BILL_TYPE, '') AS bill_type,
                ISNULL(MBH_BILL_STATUS, '') AS bill_status,
                ISNULL(MBH_TOT_SAL_QTY, 0) AS total_qty,
                ISNULL(MBH_DISC_AMOUNT, 0) AS discount_amt,
                ISNULL(MBH_BILL_AMOUNT, 0) AS bill_amount
            FROM dbo.med_bill_hdr WITH (NOLOCK)
            WHERE OPERATION = 'New'
              AND MBH_BILL_CUST_CODE = ?
              AND mbh_locaid IN ({ph})
            ORDER BY MBH_BILL_DATE DESC, MBH_BILL_NO DESC
            """,
            [cust_code, *locaids],
            timeout=45,
        )
    return {
        "profile": {
            "cust_code": c.cust_code,
            "cust_name": c.cust_name,
            "phone": c.phone,
            "city": c.city,
            "email": c.email,
            "total_bills": c.total_bills,
            "total_spend": round(c.total_spend, 2),
            "avg_bill_value": round(c.avg_bill_value, 2),
            "first_bill_date": c.first_bill_date.isoformat() if c.first_bill_date else None,
            "last_bill_date": c.last_bill_date.isoformat() if c.last_bill_date else None,
            "primary_division": c.primary_division,
            "is_repeat": c.is_repeat,
            "is_walkin": c.is_walkin,
        },
        "bills": bills,
    }
