"""Business comparisons router: MoM, YoY, FY (Apr-Mar), Branch vs Branch, Quarterly."""

from __future__ import annotations

import datetime as dt
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permission, scope_locaids
from app.db.app_db import get_app_db
from app.services.analytics import get_comparison_report, get_data_freshness, get_fy_matrix

router = APIRouter(prefix="/api/comparisons", tags=["comparisons"])


@router.get("")
def compare(
    mode: str = Query("fy", pattern="^(mom|yoy|fy|quarterly|branch|custom)$"),
    branch: str = Query("ALL"),
    curr_start: dt.date | None = Query(None),
    curr_end: dt.date | None = Query(None),
    prev_start: dt.date | None = Query(None),
    prev_end: dt.date | None = Query(None),
    branch_a: str | None = Query(None),
    branch_b: str | None = Query(None),
    auth: AuthContext = Depends(require_permission("comparisons.view")),
    db: Session = Depends(get_app_db),
):
    locaids = scope_locaids(db, auth, branch)
    fresh = get_data_freshness(db)
    anchor = dt.date.fromisoformat(fresh["source_max_date"]) if fresh["source_max_date"] else dt.date.today()

    if not curr_start or not curr_end or not prev_start or not prev_end:
        if mode == "mom":
            # Full previous month vs month before (avoids partial-month distortion)
            last_full_end = dt.date(anchor.year, anchor.month, 1) - dt.timedelta(days=1)
            c_s = dt.date(last_full_end.year, last_full_end.month, 1)
            c_e = last_full_end
            p_e = c_s - dt.timedelta(days=1)
            p_s = dt.date(p_e.year, p_e.month, 1)
        elif mode == "quarterly":
            c_e = anchor
            c_s = anchor - dt.timedelta(days=89)
            p_e = c_s - dt.timedelta(days=1)
            p_s = p_e - dt.timedelta(days=89)
        elif mode == "fy":
            # Latest full FY vs previous FY (FY 2024-25 vs FY 2023-24)
            fy_end_yr = anchor.year if anchor.month >= 4 else anchor.year - 1
            c_s = dt.date(fy_end_yr - 1, 4, 1)
            c_e = dt.date(fy_end_yr, 3, 31)
            p_s = dt.date(fy_end_yr - 2, 4, 1)
            p_e = dt.date(fy_end_yr - 1, 3, 31)
        elif mode == "yoy":
            c_e = anchor
            c_s = dt.date(anchor.year, 1, 1)
            p_e = dt.date(anchor.year - 1, anchor.month, min(anchor.day, 28))
            p_s = dt.date(anchor.year - 1, 1, 1)
        else:
            c_e = anchor
            c_s = anchor - dt.timedelta(days=29)
            p_e = c_s - dt.timedelta(days=1)
            p_s = p_e - dt.timedelta(days=29)
        curr_start = curr_start or c_s
        curr_end = curr_end or c_e
        prev_start = prev_start or p_s
        prev_end = prev_end or p_e

    report = get_comparison_report(
        db, locaids, mode, curr_start, curr_end, prev_start, prev_end,
        compare_branch_a=branch_a, compare_branch_b=branch_b,
    )
    report["fy_matrix"] = get_fy_matrix(db, locaids)
    return report
