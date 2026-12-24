"""Authentication router: login, logout, me, change-password, heartbeat."""

from __future__ import annotations

import datetime as dt
import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.audit import log_audit
from app.core.permissions import AuthContext, build_auth_context, get_current_auth
from app.core.security import (
    create_session,
    hash_password,
    is_ip_throttled,
    record_login_attempt,
    validate_password_strength,
    verify_password,
)
from app.db.app_db import get_app_db
from app.db.models import AppSetting, BranchConfig, User

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=1, max_length=200)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=200)
    new_password: str = Field(..., min_length=10, max_length=200)


def _load_policy(db: Session) -> dict:
    settings = get_settings()
    defaults = {
        "max_login_attempts": settings.max_login_attempts,
        "login_lockout_minutes": settings.login_lockout_minutes,
        "session_lifetime_minutes": settings.session_lifetime_minutes,
        "inactivity_timeout_minutes": settings.inactivity_timeout_minutes,
    }
    row = db.query(AppSetting).filter(AppSetting.key == "session_policy").first()
    if row:
        try:
            defaults.update(json.loads(row.value_json))
        except Exception:
            pass
    return defaults


def _serialize_auth(db: Session, ctx: AuthContext, policy: dict) -> dict:
    branches = (
        db.query(BranchConfig)
        .filter(BranchConfig.branch_code.in_(ctx.allowed_branches))
        .order_by(BranchConfig.sort_order)
        .all()
    ) if ctx.allowed_branches else []
    return {
        "user": {
            "id": ctx.user.id,
            "username": ctx.user.username,
            "email": ctx.user.email,
            "full_name": ctx.user.full_name,
            "role_code": ctx.user.role.code,
            "role_name": ctx.user.role.name,
            "all_branches": ctx.user.all_branches,
            "must_change_password": ctx.user.must_change_password,
            "last_login_at": ctx.user.last_login_at.isoformat() if ctx.user.last_login_at else None,
        },
        "permissions": sorted(ctx.permissions),
        "branches": [
            {"code": b.branch_code, "name": b.branch_name, "division_group": b.division_group}
            for b in branches
        ],
        "csrf_token": ctx.session.csrf_token,
        "inactivity_timeout_minutes": int(policy["inactivity_timeout_minutes"]),
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_app_db)):
    settings = get_settings()
    policy = _load_policy(db)
    ident = payload.identifier.strip().lower()
    ip = request.client.host if request.client else "unknown"
    ua = request.headers.get("user-agent", "")

    if is_ip_throttled(db, ip, max_attempts=20, window_minutes=int(policy["login_lockout_minutes"])):
        log_audit(db, action="LOGIN_THROTTLED", module="auth", username=ident, status="BLOCKED", ip_address=ip, details={"reason": "ip_rate_limit"})
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many failed login attempts. Please wait before retrying.")

    user = db.query(User).filter((User.username == ident) | (User.email == ident)).first()
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)

    if not user:
        record_login_attempt(db, ident, ip, False, "unknown_user")
        log_audit(db, action="LOGIN_FAILED", module="auth", username=ident, status="FAILED", ip_address=ip, details={"reason": "invalid_credentials"})
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username/email or password.")

    if user.locked_until and user.locked_until > now:
        mins_left = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        record_login_attempt(db, ident, ip, False, "account_locked")
        log_audit(db, action="LOGIN_LOCKED", module="auth", user_id=user.id, username=user.username, status="BLOCKED", ip_address=ip, details={"minutes_left": mins_left})
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail=f"Account temporarily locked. Try again in {mins_left} minute(s).")

    if not user.is_active:
        record_login_attempt(db, ident, ip, False, "inactive_user")
        log_audit(db, action="LOGIN_FAILED", module="auth", user_id=user.id, username=user.username, status="BLOCKED", ip_address=ip, details={"reason": "inactive"})
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account has been deactivated. Contact Super Admin.")

    if not verify_password(payload.password, user.password_hash):
        user.failed_attempts += 1
        max_att = int(policy["max_login_attempts"])
        if user.failed_attempts >= max_att:
            user.locked_until = now + dt.timedelta(minutes=int(policy["login_lockout_minutes"]))
        record_login_attempt(db, ident, ip, False, "wrong_password")
        log_audit(db, action="LOGIN_FAILED", module="auth", user_id=user.id, username=user.username, status="FAILED", ip_address=ip, details={"failed_attempts": user.failed_attempts})
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username/email or password.")

    # Success
    user.failed_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    raw_token, sess = create_session(
        db, user, ip_address=ip, user_agent=ua, lifetime_minutes=int(policy["session_lifetime_minutes"])
    )
    record_login_attempt(db, ident, ip, True, "ok")
    log_audit(db, action="LOGIN_SUCCESS", module="auth", user_id=user.id, username=user.username, resource_type="session", resource_id=sess.id, status="SUCCESS", ip_address=ip)

    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=int(policy["session_lifetime_minutes"]) * 60,
        path="/",
    )
    ctx = build_auth_context(db, user, sess)
    return _serialize_auth(db, ctx, policy)


@router.get("/me")
def me(ctx: AuthContext = Depends(get_current_auth), db: Session = Depends(get_app_db)):
    return _serialize_auth(db, ctx, _load_policy(db))


@router.post("/heartbeat")
def heartbeat(ctx: AuthContext = Depends(get_current_auth)):
    return {"ok": True, "last_activity_at": ctx.session.last_activity_at.isoformat()}


@router.post("/logout")
def logout(request: Request, response: Response, ctx: AuthContext = Depends(get_current_auth), db: Session = Depends(get_app_db)):
    settings = get_settings()
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    ctx.session.revoked_at = now
    log_audit(
        db,
        action="LOGOUT",
        module="auth",
        user_id=ctx.user.id,
        username=ctx.user.username,
        resource_type="session",
        resource_id=ctx.session.id,
        status="SUCCESS",
        ip_address=request.client.host if request.client else "",
    )
    response.delete_cookie(settings.session_cookie_name, path="/")
    return {"ok": True}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    ctx: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_app_db),
):
    if not verify_password(payload.current_password, ctx.user.password_hash):
        log_audit(db, action="PASSWORD_CHANGE_FAILED", module="auth", user_id=ctx.user.id, username=ctx.user.username, status="FAILED", ip_address=request.client.host if request.client else "")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    ok, msg = validate_password_strength(payload.new_password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    if verify_password(payload.new_password, ctx.user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password must differ from current password.")

    ctx.user.password_hash = hash_password(payload.new_password)
    ctx.user.must_change_password = False
    ctx.user.password_changed_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    log_audit(
        db,
        action="PASSWORD_CHANGED",
        module="auth",
        user_id=ctx.user.id,
        username=ctx.user.username,
        resource_type="user",
        resource_id=ctx.user.id,
        status="SUCCESS",
        ip_address=request.client.host if request.client else "",
    )
    return {"ok": True, "message": "Password changed successfully."}
