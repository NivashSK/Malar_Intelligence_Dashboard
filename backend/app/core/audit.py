"""Append-only, SHA-256 hash-chained audit logger."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog


def _compute_entry_hash(
    prev_hash: str,
    created_at_iso: str,
    username: str,
    action: str,
    module: str,
    resource_type: str,
    resource_id: str,
    status: str,
    details_json: str,
) -> str:
    payload = "|".join(
        [prev_hash, created_at_iso, username, action, module, resource_type, resource_id, status, details_json]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def log_audit(
    db: Session,
    *,
    action: str,
    module: str,
    user_id: int | None = None,
    username: str | None = None,
    resource_type: str | None = None,
    resource_id: str | int | None = None,
    status: str = "SUCCESS",
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
    commit: bool = True,
) -> AuditLog:
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    last = db.query(AuditLog.entry_hash).order_by(AuditLog.id.desc()).first()
    prev_hash = last[0] if last else "0" * 64
    res_id_str = str(resource_id)[:120] if resource_id is not None else ""
    details_json = json.dumps(details or {}, default=str, ensure_ascii=False)
    entry_hash = _compute_entry_hash(
        prev_hash,
        now.isoformat(timespec="seconds"),
        username or "anonymous",
        action,
        module,
        resource_type or "",
        res_id_str,
        status,
        details_json,
    )
    row = AuditLog(
        user_id=user_id,
        username=(username or "anonymous")[:64],
        action=action[:80],
        module=module[:50],
        resource_type=(resource_type or "")[:60] or None,
        resource_id=res_id_str or None,
        status=status[:20],
        details_json=details_json,
        ip_address=(ip_address or "")[:64] or None,
        created_at=now,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    db.add(row)
    if commit:
        db.commit()
    else:
        db.flush()
    return row
