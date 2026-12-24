"""Sales management & exports router."""

from __future__ import annotations

import datetime as dt
from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.permissions import AuthContext, require_permission, scope_locaids
from app.db.app_db import get_app_db
from app.services.analytics import get_data_freshness, get_sales_report
from app.services.exports import build_csv_bytes, build_xlsx_bytes

router = APIRouter(prefix="/api/sales", tags=["sales"])


def _default_dates(db: Session, date_from: dt.date | None, date_to: dt.date | None) -> tuple[dt.date, dt.date]:
    fresh = get_data_freshness(db)
    anchor = dt.date.fromisoformat(fresh["source_max_date"]) if fresh["source_max_date"] else dt.date.today()
    end_d = date_to or anchor
    start_d = date_from or (end_d - dt.timedelta(days=89))
    return start_d, end_d


@router.get("")
def sales_report(
    request: Request,
    branch: str = Query("ALL"),
    granularity: str = Query("monthly", pattern="^(daily|weekly|monthly|quarterly|yearly|fy)$"),
    date_from: dt.date | None = Query(None),
    date_to: dt.date | None = Query(None),
    auth: AuthContext = Depends(require_permission("sales.view")),
    db: Session = Depends(get_app_db),
):
    locaids = scope_locaids(db, auth, branch)
    s, e = _default_dates(db, date_from, date_to)
    data = get_sales_report(db, locaids, granularity, s, e)
    log_audit(
        db,
        action="SALES_REPORT_VIEWED",
        module="sales",
        user_id=auth.user.id,
        username=auth.user.username,
        resource_type="report",
        resource_id=f"{granularity}:{branch}:{s}:{e}",
        ip_address=request.client.host if request.client else "",
    )
    return {"date_from": s.isoformat(), "date_to": e.isoformat(), **data}


@router.get("/export")
def export_sales(
    request: Request,
    fmt: str = Query("csv", pattern="^(csv|xlsx)$"),
    branch: str = Query("ALL"),
    granularity: str = Query("monthly", pattern="^(daily|weekly|monthly|quarterly|yearly|fy)$"),
    date_from: dt.date | None = Query(None),
    date_to: dt.date | None = Query(None),
    auth: AuthContext = Depends(require_permission("reports.export")),
    db: Session = Depends(get_app_db),
):
    locaids = scope_locaids(db, auth, branch)
    s, e = _default_dates(db, date_from, date_to)
    data = get_sales_report(db, locaids, granularity, s, e)
    headers = ["Period", "Bills", "Qty", "Gross Sales (INR)", "Discounts (INR)", "GST (INR)", "Avg Bill (INR)", "Cancelled Bills", "Cancelled Amt (INR)"]
    keys = ["period", "bills", "qty", "sales", "discounts", "gst", "avg_bill", "cancels", "cancel_amt"]
    log_audit(
        db,
        action="REPORT_EXPORTED",
        module="sales",
        user_id=auth.user.id,
        username=auth.user.username,
        resource_type=f"sales_{fmt}",
        resource_id=f"{granularity}:{branch}:{s}:{e}",
        ip_address=request.client.host if request.client else "",
        details={"rows": len(data["series"])},
    )
    if fmt == "xlsx":
        content = build_xlsx_bytes(f"Sales_{granularity}", headers, data["series"], keys)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="malar_silks_sales_{granularity}_{s}_{e}.xlsx"'},
        )
    content = build_csv_bytes(headers, data["series"], keys)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="malar_silks_sales_{granularity}_{s}_{e}.csv"'},
    )
