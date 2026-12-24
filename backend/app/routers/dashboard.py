"""Executive Dashboard router."""

from __future__ import annotations

import datetime as dt
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permission, scope_locaids
from app.db.app_db import get_app_db
from app.services.analytics import get_dashboard_summary

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
def dashboard(
    branch: str = Query("ALL"),
    date_from: dt.date | None = Query(None),
    date_to: dt.date | None = Query(None),
    item_group: str = Query("ALL"),
    auth: AuthContext = Depends(require_permission("dashboard.view")),
    db: Session = Depends(get_app_db),
):
    locaids = scope_locaids(db, auth, branch)
    return get_dashboard_summary(db, locaids, date_from=date_from, date_to=date_to, item_group=item_group)
