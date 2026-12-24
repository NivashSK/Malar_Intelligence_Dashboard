"""Inventory, stock movement, transfers, and physical audit router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.permissions import AuthContext, require_permission, scope_locaids
from app.db.app_db import get_app_db
from app.services.exports import build_csv_bytes, build_xlsx_bytes
from app.services.inventory import get_inventory_overview, get_transfer_summary

router = APIRouter(prefix="/api/inventory", tags=["inventory"])


@router.get("")
def inventory_overview(
    branch: str = Query("ALL"),
    search: str = Query(""),
    velocity: str = Query("ALL"),
    item_group: str = Query("ALL"),
    sort_by: str = Query("sold_amt"),
    sort_dir: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    auth: AuthContext = Depends(require_permission("inventory.view")),
    db: Session = Depends(get_app_db),
):
    locaids = scope_locaids(db, auth, branch)
    return get_inventory_overview(
        db, locaids, search=search, velocity=velocity, item_group=item_group,
        sort_by=sort_by, sort_dir=sort_dir, page=page, page_size=page_size,
    )


@router.get("/transfers")
def inventory_transfers(
    limit: int = Query(30, ge=1, le=100),
    auth: AuthContext = Depends(require_permission("inventory.view")),
    db: Session = Depends(get_app_db),
):
    return get_transfer_summary(db, limit=limit)


@router.get("/export")
def export_inventory(
    request: Request,
    fmt: str = Query("csv", pattern="^(csv|xlsx)$"),
    branch: str = Query("ALL"),
    auth: AuthContext = Depends(require_permission("reports.export")),
    db: Session = Depends(get_app_db),
):
    locaids = scope_locaids(db, auth, branch)
    data = get_inventory_overview(db, locaids, page=1, page_size=1000)
    headers = ["Item Code", "Item Name", "Category", "Location", "Purchased Qty", "Pur Ret Qty", "Sold Qty", "Sold Amt (INR)", "Sales Ret Qty", "Net Flow Qty", "Avg Monthly Qty", "Velocity", "Last Sold Month"]
    keys = ["item_code", "item_name", "item_group", "location_name", "purchased_qty", "purchase_ret_qty", "sold_qty", "sold_amt", "sales_ret_qty", "net_flow_qty", "avg_monthly_sales_qty", "velocity_class", "last_sold_month"]
    log_audit(
        db, action="REPORT_EXPORTED", module="inventory",
        user_id=auth.user.id, username=auth.user.username,
        resource_type=f"inventory_{fmt}", resource_id=branch,
        ip_address=request.client.host if request.client else "",
        details={"rows": len(data["items"])},
    )
    if fmt == "xlsx":
        return Response(
            content=build_xlsx_bytes("Inventory_Flow", headers, data["items"], keys),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="malar_silks_inventory_{branch}.xlsx"'},
        )
    return Response(
        content=build_csv_bytes(headers, data["items"], keys),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="malar_silks_inventory_{branch}.csv"'},
    )
