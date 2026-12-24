"""Read-only, searchable audit log viewer router (append-only protection)."""

from __future__ import annotations

import datetime as dt
import json

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.permissions import AuthContext, require_permission
from app.db.app_db import get_app_db
from app.db.models import AuditLog

router = APIRouter(prefix="/api/audit-logs", tags=["audit"])


@router.get("")
def list_audit_logs(
    search: str = Query(""),
    module: str = Query("ALL"),
    status_filter: str = Query("ALL"),
    date_from: dt.date | None = Query(None),
    date_to: dt.date | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    auth: AuthContext = Depends(require_permission("audit.view")),
    db: Session = Depends(get_app_db),
):
    q = db.query(AuditLog)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                AuditLog.username.ilike(like),
                AuditLog.action.ilike(like),
                AuditLog.resource_id.ilike(like),
                AuditLog.details_json.ilike(like),
            )
        )
    if module and module != "ALL":
        q = q.filter(AuditLog.module == module)
    if status_filter and status_filter != "ALL":
        q = q.filter(AuditLog.status == status_filter)
    if date_from:
        q = q.filter(AuditLog.created_at >= dt.datetime.combine(date_from, dt.time.min))
    if date_to:
        q = q.filter(AuditLog.created_at <= dt.datetime.combine(date_to, dt.time.max))

    total = q.count()
    rows = q.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "logs": [
            {
                "id": r.id,
                "username": r.username,
                "action": r.action,
                "module": r.module,
                "resource_type": r.resource_type,
                "resource_id": r.resource_id,
                "status": r.status,
                "details": json.loads(r.details_json) if r.details_json else {},
                "ip_address": r.ip_address,
                "created_at": r.created_at.isoformat(),
                "entry_hash_prefix": r.entry_hash[:12],
            }
            for r in rows
        ],
    }
