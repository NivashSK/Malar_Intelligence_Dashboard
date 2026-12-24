"""User management, roles, permissions, branch assignments, and admin password reset router."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.permissions import AuthContext, compute_user_permissions, require_permission
from app.core.security import hash_password, validate_password_strength
from app.db.app_db import get_app_db
from app.db.models import (
    AuditLog,
    BranchConfig,
    Permission,
    Role,
    User,
    UserBranchAccess,
    UserPermissionOverride,
    UserSession,
)

router = APIRouter(prefix="/api/users", tags=["users"])


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(..., min_length=5, max_length=120)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=10, max_length=200)
    role_code: str = Field(...)
    all_branches: bool = False
    branch_codes: list[str] = Field(default_factory=list)
    permission_overrides: dict[str, bool] = Field(default_factory=dict)


class UpdateUserRequest(BaseModel):
    full_name: str | None = None
    email: str | None = None
    role_code: str | None = None
    is_active: bool | None = None
    all_branches: bool | None = None
    branch_codes: list[str] | None = None
    permission_overrides: dict[str, bool] | None = None


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=10, max_length=200)
    must_change_password: bool = True


def _serialize_user(u: User) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "email": u.email,
        "full_name": u.full_name,
        "role_code": u.role.code,
        "role_name": u.role.name,
        "is_active": u.is_active,
        "all_branches": u.all_branches,
        "branch_codes": [ba.branch_code for ba in u.branch_access],
        "permissions": sorted(compute_user_permissions(u)),
        "permission_overrides": {o.permission.code: o.granted for o in u.extra_permissions if o.permission},
        "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        "locked_until": u.locked_until.isoformat() if u.locked_until else None,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }


@router.get("/meta")
def user_meta(
    auth: AuthContext = Depends(require_permission("users.manage")),
    db: Session = Depends(get_app_db),
):
    roles = [
        {"code": r.code, "name": r.name, "description": r.description, "permissions": [rp.permission.code for rp in r.permissions if rp.permission]}
        for r in db.query(Role).order_by(Role.id).all()
    ]
    perms = [
        {"code": p.code, "module": p.module, "name": p.name, "description": p.description}
        for p in db.query(Permission).order_by(Permission.id).all()
    ]
    branches = [
        {"code": b.branch_code, "name": b.branch_name, "is_sales_branch": b.is_sales_branch}
        for b in db.query(BranchConfig).filter(BranchConfig.is_sales_branch == True).order_by(BranchConfig.sort_order).all()  # noqa: E712
    ]
    return {"roles": roles, "permissions": perms, "branches": branches}


@router.get("")
def list_users(
    search: str = Query(""),
    role_code: str = Query("ALL"),
    status_filter: str = Query("ALL"),
    auth: AuthContext = Depends(require_permission("users.manage")),
    db: Session = Depends(get_app_db),
):
    q = db.query(User).join(Role)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(or_(User.username.ilike(like), User.full_name.ilike(like), User.email.ilike(like)))
    if role_code != "ALL":
        q = q.filter(Role.code == role_code)
    if status_filter == "ACTIVE":
        q = q.filter(User.is_active == True)  # noqa: E712
    elif status_filter == "INACTIVE":
        q = q.filter(User.is_active == False)  # noqa: E712
    users = q.order_by(User.created_at.desc()).all()
    return {"total": len(users), "users": [_serialize_user(u) for u in users]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: CreateUserRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("users.manage")),
    db: Session = Depends(get_app_db),
):
    uname = payload.username.strip().lower()
    email = payload.email.strip().lower()
    if db.query(User).filter(or_(User.username == uname, User.email == email)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username or email already exists.")
    role = db.query(Role).filter(Role.code == payload.role_code).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role code.")
    ok, msg = validate_password_strength(payload.password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    user = User(
        username=uname,
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
        all_branches=payload.all_branches or role.code == "SUPER_ADMIN",
        must_change_password=False,
    )
    db.add(user)
    db.flush()

    for bc in payload.branch_codes:
        db.add(UserBranchAccess(user_id=user.id, branch_code=bc.upper().strip()))

    if payload.permission_overrides:
        perm_map = {p.code: p for p in db.query(Permission).all()}
        for pc, granted in payload.permission_overrides.items():
            if pc in perm_map:
                db.add(UserPermissionOverride(user_id=user.id, permission_id=perm_map[pc].id, granted=bool(granted)))

    log_audit(
        db, action="USER_CREATED", module="users",
        user_id=auth.user.id, username=auth.user.username,
        resource_type="user", resource_id=user.id,
        ip_address=request.client.host if request.client else "",
        details={"new_username": uname, "role": role.code, "branches": payload.branch_codes, "all_branches": user.all_branches},
    )
    db.refresh(user)
    return _serialize_user(user)


@router.patch("/{user_id}")
def update_user(
    user_id: int,
    payload: UpdateUserRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("users.manage")),
    db: Session = Depends(get_app_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == auth.user.id and payload.is_active is False:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot deactivate your own account.")

    changes = {}
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
        changes["full_name"] = user.full_name
    if payload.email is not None:
        user.email = payload.email.strip().lower()
        changes["email"] = user.email
    if payload.role_code is not None:
        role = db.query(Role).filter(Role.code == payload.role_code).first()
        if not role:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role code.")
        user.role_id = role.id
        changes["role_code"] = role.code
    if payload.is_active is not None:
        user.is_active = payload.is_active
        changes["is_active"] = payload.is_active
        if not payload.is_active:
            now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
            db.query(UserSession).filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).update({"revoked_at": now})
    if payload.all_branches is not None:
        user.all_branches = payload.all_branches
        changes["all_branches"] = payload.all_branches
    if payload.branch_codes is not None:
        db.query(UserBranchAccess).filter(UserBranchAccess.user_id == user.id).delete()
        for bc in payload.branch_codes:
            db.add(UserBranchAccess(user_id=user.id, branch_code=bc.upper().strip()))
        changes["branch_codes"] = payload.branch_codes
    if payload.permission_overrides is not None:
        db.query(UserPermissionOverride).filter(UserPermissionOverride.user_id == user.id).delete()
        perm_map = {p.code: p for p in db.query(Permission).all()}
        for pc, granted in payload.permission_overrides.items():
            if pc in perm_map:
                db.add(UserPermissionOverride(user_id=user.id, permission_id=perm_map[pc].id, granted=bool(granted)))
        changes["permission_overrides"] = payload.permission_overrides

    log_audit(
        db, action="USER_UPDATED", module="users",
        user_id=auth.user.id, username=auth.user.username,
        resource_type="user", resource_id=user.id,
        ip_address=request.client.host if request.client else "",
        details={"target_username": user.username, "changes": changes},
    )
    db.refresh(user)
    return _serialize_user(user)


@router.post("/{user_id}/reset-password")
def reset_password(
    user_id: int,
    payload: ResetPasswordRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("users.manage")),
    db: Session = Depends(get_app_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    ok, msg = validate_password_strength(payload.new_password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    user.password_hash = hash_password(payload.new_password)
    user.failed_attempts = 0
    user.locked_until = None
    user.must_change_password = payload.must_change_password
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    db.query(UserSession).filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).update({"revoked_at": now})
    log_audit(
        db, action="PASSWORD_RESET_BY_ADMIN", module="users",
        user_id=auth.user.id, username=auth.user.username,
        resource_type="user", resource_id=user.id,
        ip_address=request.client.host if request.client else "",
        details={"target_username": user.username},
    )
    return {"ok": True, "message": f"Password reset for '{user.username}'. Active sessions revoked."}


@router.get("/{user_id}/activity")
def user_activity(
    user_id: int,
    auth: AuthContext = Depends(require_permission("users.manage")),
    db: Session = Depends(get_app_db),
):
    logs = db.query(AuditLog).filter(AuditLog.user_id == user_id).order_by(AuditLog.id.desc()).limit(30).all()
    return {
        "activity": [
            {
                "id": l.id, "action": l.action, "module": l.module, "status": l.status,
                "resource_id": l.resource_id, "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ]
    }
