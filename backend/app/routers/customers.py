"""Customers router: profiles, repeat buyers, search, purchase history drill-down."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.permissions import AuthContext, require_permission, scope_locaids
from app.db.app_db import get_app_db
from app.services.customers import get_customer_detail, list_customers
from app.services.exports import build_csv_bytes, build_xlsx_bytes

router = APIRouter(prefix="/api/customers", tags=["customers"])


@router.get("")
def customers(
    branch: str = Query("ALL"),
    search: str = Query(""),
    segment: str = Query("ALL"),
    sort_by: str = Query("total_spend"),
    sort_dir: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    auth: AuthContext = Depends(require_permission("customers.view")),
    db: Session = Depends(get_app_db),
):
    locaids = scope_locaids(db, auth, branch)
    return list_customers(db, locaids, search=search, segment=segment, sort_by=sort_by, sort_dir=sort_dir, page=page, page_size=page_size)


@router.get("/export")
def export_customers(
    request: Request,
    fmt: str = Query("csv", pattern="^(csv|xlsx)$"),
    branch: str = Query("ALL"),
    segment: str = Query("REPEAT"),
    auth: AuthContext = Depends(require_permission("reports.export")),
    db: Session = Depends(get_app_db),
):
    locaids = scope_locaids(db, auth, branch)
    data = list_customers(db, locaids, segment=segment, page=1, page_size=2000)
    headers = ["Customer Code", "Name", "Phone", "City", "Bills", "Total Spend (INR)", "Avg Bill (INR)", "First Purchase", "Last Purchase", "Division", "Repeat"]
    keys = ["cust_code", "cust_name", "phone", "city", "total_bills", "total_spend", "avg_bill_value", "first_bill_date", "last_bill_date", "primary_division", "is_repeat"]
    log_audit(
        db, action="REPORT_EXPORTED", module="customers",
        user_id=auth.user.id, username=auth.user.username,
        resource_type=f"customers_{fmt}", resource_id=f"{branch}:{segment}",
        ip_address=request.client.host if request.client else "",
        details={"rows": len(data["customers"])},
    )
    if fmt == "xlsx":
        return Response(
            content=build_xlsx_bytes("Customers", headers, data["customers"], keys),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="malar_silks_customers_{segment}.xlsx"'},
        )
    return Response(
        content=build_csv_bytes(headers, data["customers"], keys),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="malar_silks_customers_{segment}.csv"'},
    )


@router.get("/{cust_code}")
def customer_detail(
    cust_code: int,
    branch: str = Query("ALL"),
    auth: AuthContext = Depends(require_permission("customers.view")),
    db: Session = Depends(get_app_db),
):
    locaids = scope_locaids(db, auth, branch)
    data = get_customer_detail(db, cust_code, locaids)
    if not data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    return data
