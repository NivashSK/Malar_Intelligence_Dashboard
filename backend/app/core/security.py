"""Password hashing (Argon2id), session token management, CSRF, and brute-force throttling."""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import re
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import LoginAttempt, User, UserSession

_ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16)


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError, Exception):
        return False


def validate_password_strength(password: str) -> tuple[bool, str]:
    if len(password) < 10:
        return False, "Password must be at least 10 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must contain at least one digit."
    if not re.search(r"[^A-Za-z0-9]", password):
        return False, "Password must contain at least one special character."
    return True, ""


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_csrf(expected: str, provided: str | None) -> bool:
    if not expected or not provided:
        return False
    return hmac.compare_digest(expected, provided)


def create_session(
    db: Session,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
    lifetime_minutes: int | None = None,
) -> tuple[str, UserSession]:
    settings = get_settings()
    ttl = lifetime_minutes or settings.session_lifetime_minutes
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(24)
    session = UserSession(
        token_hash=hash_token(raw_token),
        csrf_token=csrf_token,
        user_id=user.id,
        ip_address=(ip_address or "")[:64],
        user_agent=(user_agent or "")[:255],
        created_at=now,
        last_activity_at=now,
        expires_at=now + dt.timedelta(minutes=ttl),
    )
    db.add(session)
    db.flush()
    return raw_token, session


def get_valid_session(
    db: Session,
    raw_token: str | None,
    inactivity_minutes: int | None = None,
    touch: bool = True,
) -> UserSession | None:
    if not raw_token:
        return None
    settings = get_settings()
    idle_limit = inactivity_minutes or settings.inactivity_timeout_minutes
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    sess = db.query(UserSession).filter(UserSession.token_hash == hash_token(raw_token)).first()
    if not sess or sess.revoked_at is not None:
        return None
    if sess.expires_at < now:
        sess.revoked_at = now
        db.commit()
        return None
    if sess.last_activity_at + dt.timedelta(minutes=idle_limit) < now:
        sess.revoked_at = now
        db.commit()
        return None
    if touch:
        sess.last_activity_at = now
        db.commit()
    return sess


def is_ip_throttled(db: Session, ip_address: str, max_attempts: int = 20, window_minutes: int = 15) -> bool:
    cutoff = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(minutes=window_minutes)
    cnt = (
        db.query(LoginAttempt)
        .filter(
            LoginAttempt.ip_address == ip_address,
            LoginAttempt.success == False,  # noqa: E712
            LoginAttempt.attempted_at >= cutoff,
        )
        .count()
    )
    return cnt >= max_attempts


def record_login_attempt(db: Session, identifier: str, ip_address: str | None, success: bool, reason: str = "") -> None:
    db.add(
        LoginAttempt(
            identifier=identifier[:120].lower(),
            ip_address=(ip_address or "")[:64],
            success=success,
            reason=reason[:120],
        )
    )
    db.flush()
