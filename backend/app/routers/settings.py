"""Application settings, branch/division mapping, and manual read-only sync trigger."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.permissions import AuthContext, require_permission
from app.db.app_db import SessionLocal, get_app_db
from app.db.models import AppSetting, BranchConfig, RptSyncLog
from app.db.sync_mart import run_full_sync

router = APIRouter(prefix="/api/settings", tags=["settings"])


class UpdateSettingRequest(BaseModel):
    value: dict[str, Any]


class UpdateBranchRequest(BaseModel):
    branch_name: str
    division_group: str
    erp_locaid_csv: str
    address: str | None = None
    phone: str | None = None
    gstin: str | None = None
    is_active: bool = True


@router.get("")
def get_settings_all(
    auth: AuthContext = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_app_db),
):
    settings_rows = db.query(AppSetting).all()
    branches = db.query(BranchConfig).order_by(BranchConfig.sort_order).all()
    sync_logs = db.query(RptSyncLog).order_by(RptSyncLog.id.desc()).limit(10).all()
    return {
        "settings": {
            r.key: {
                "category": r.category,
                "value": json.loads(r.value_json),
                "description": r.description,
                "updated_by": r.updated_by,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in settings_rows
        },
        "branches": [
            {
                "id": b.id,
                "branch_code": b.branch_code,
                "branch_name": b.branch_name,
                "division_group": b.division_group,
                "erp_locaid_csv": b.erp_locaid_csv,
                "address": b.address,
                "phone": b.phone,
                "gstin": b.gstin,
                "is_sales_branch": b.is_sales_branch,
                "is_active": b.is_active,
            }
            for b in branches
        ],
        "sync_history": [
            {
                "id": s.id,
                "source_name": s.source_name,
                "sync_type": s.sync_type,
                "status": s.status,
                "rows_processed": s.rows_processed,
                "duration_seconds": s.duration_seconds,
                "source_max_date": s.source_max_date.isoformat() if s.source_max_date else None,
                "message": s.message,
                "started_at": s.started_at.isoformat() if s.started_at else None,
            }
            for s in sync_logs
        ],
    }


@router.put("/{key}")
def update_setting(
    key: str,
    payload: UpdateSettingRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_app_db),
):
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Setting key not found.")
    row.value_json = json.dumps(payload.value)
    row.updated_by = auth.user.username
    log_audit(
        db, action="SETTING_UPDATED", module="settings",
        user_id=auth.user.id, username=auth.user.username,
        resource_type="setting", resource_id=key,
        ip_address=request.client.host if request.client else "",
        details=payload.value,
    )
    return {"ok": True, "key": key}


@router.put("/branches/{branch_code}")
def update_branch(
    branch_code: str,
    payload: UpdateBranchRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_app_db),
):
    b = db.query(BranchConfig).filter(BranchConfig.branch_code == branch_code).first()
    if not b:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found.")
    b.branch_name = payload.branch_name.strip()
    b.division_group = payload.division_group.strip().upper()
    b.erp_locaid_csv = payload.erp_locaid_csv.strip()
    b.address = payload.address
    b.phone = payload.phone
    b.gstin = payload.gstin
    b.is_active = payload.is_active
    log_audit(
        db, action="BRANCH_CONFIG_UPDATED", module="settings",
        user_id=auth.user.id, username=auth.user.username,
        resource_type="branch", resource_id=branch_code,
        ip_address=request.client.host if request.client else "",
        details=payload.model_dump(),
    )
    return {"ok": True}


def _bg_sync():
    with SessionLocal() as db:
        run_full_sync(db, source_name="active")


@router.post("/sync")
def trigger_sync(
    background_tasks: BackgroundTasks,
    request: Request,
    auth: AuthContext = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_app_db),
):
    running = db.query(RptSyncLog).filter(RptSyncLog.status == "RUNNING").first()
    if running:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A reporting mart sync is already running.")
    background_tasks.add_task(_bg_sync)
    log_audit(
        db, action="REPORTING_SYNC_TRIGGERED", module="settings",
        user_id=auth.user.id, username=auth.user.username,
        resource_type="sync", resource_id="active",
        ip_address=request.client.host if request.client else "",
    )
    return {"ok": True, "message": "Read-only reporting mart sync started in background."}
