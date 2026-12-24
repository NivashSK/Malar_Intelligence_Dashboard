"""Bill retrieval & DUPLICATE COPY PDF generation router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.permissions import AuthContext, require_permission, scope_locaids
from app.db.app_db import get_app_db
from app.services.bills import generate_duplicate_bill_pdf, get_bill_detail, search_bills

router = APIRouter(prefix="/api/bills", tags=["bills"])


@router.get("")
def find_bills(
    branch: str = Query("ALL"),
    bill_no: str = Query(""),
    customer: str = Query(""),
    mobile: str = Query(""),
    date_from: str = Query(""),
    date_to: str = Query(""),
    include_cancelled: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    auth: AuthContext = Depends(require_permission("bills.retrieve")),
    db: Session = Depends(get_app_db),
):
    locaids = scope_locaids(db, auth, branch)
    return search_bills(
        db, locaids, bill_no=bill_no, customer=customer, mobile=mobile,
        date_from=date_from, date_to=date_to, include_cancelled=include_cancelled,
        page=page, page_size=page_size,
    )


@router.get("/{bill_no}")
def retrieve_bill(
    bill_no: int,
    request: Request,
    auth: AuthContext = Depends(require_permission("bills.retrieve")),
    db: Session = Depends(get_app_db),
):
    data = get_bill_detail(db, bill_no, auth.allowed_locaids)
    if not data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bill not found or outside your authorized showroom(s).")
    log_audit(
        db, action="BILL_RETRIEVED", module="bills",
        user_id=auth.user.id, username=auth.user.username,
        resource_type="bill", resource_id=bill_no,
        ip_address=request.client.host if request.client else "",
        details={"bill_date": data["header"]["bill_date"], "amount": data["header"]["bill_amount"]},
    )
    return data


@router.get("/{bill_no}/pdf")
def duplicate_bill_pdf(
    bill_no: int,
    request: Request,
    auth: AuthContext = Depends(require_permission("bills.print")),
    db: Session = Depends(get_app_db),
):
    data = get_bill_detail(db, bill_no, auth.allowed_locaids)
    if not data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bill not found or outside your authorized showroom(s).")
    pdf_bytes = generate_duplicate_bill_pdf(data, generated_by=auth.user.username)
    log_audit(
        db, action="DUPLICATE_BILL_PRINTED", module="bills",
        user_id=auth.user.id, username=auth.user.username,
        resource_type="bill_pdf", resource_id=bill_no,
        ip_address=request.client.host if request.client else "",
        details={"bill_date": data["header"]["bill_date"], "amount": data["header"]["bill_amount"]},
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="MalarSilks_DUPLICATE_{bill_no}.pdf"'},
    )
