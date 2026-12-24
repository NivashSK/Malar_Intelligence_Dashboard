"""Secure CLI to create the initial Super Admin account (no hardcoded default password)."""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.audit import log_audit
from app.core.security import hash_password, validate_password_strength
from app.db.app_db import SessionLocal
from app.db.models import Role, User


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or reset the initial Malar Silks Super Admin user.")
    parser.add_argument("--username", required=True, help="Login username")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument("--full-name", default="Malar Silks Super Admin", help="Display name")
    parser.add_argument("--password-env", default="", help="Optional env var name containing password")
    args = parser.parse_args()

    password = ""
    if args.password_env:
        password = os.environ.get(args.password_env, "")
    if not password:
        password = getpass.getpass("Enter strong Super Admin password: ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("ERROR: Passwords do not match.")
            sys.exit(1)

    ok, msg = validate_password_strength(password)
    if not ok:
        print(f"ERROR: {msg}")
        sys.exit(1)

    with SessionLocal() as db:
        role = db.query(Role).filter(Role.code == "SUPER_ADMIN").first()
        if not role:
            print("ERROR: SUPER_ADMIN role missing. Run scripts/init_app_db.py first.")
            sys.exit(1)

        existing = db.query(User).filter(User.username == args.username.strip().lower()).first()
        if existing:
            print(f"User '{existing.username}' already exists. Refusing to overwrite password silently.")
            sys.exit(1)

        user = User(
            username=args.username.strip().lower(),
            email=args.email.strip().lower(),
            full_name=args.full_name.strip(),
            password_hash=hash_password(password),
            role_id=role.id,
            is_active=True,
            all_branches=True,
            must_change_password=False,
        )
        db.add(user)
        db.flush()
        log_audit(
            db,
            action="USER_BOOTSTRAP_SUPER_ADMIN",
            module="users",
            user_id=user.id,
            username="cli-bootstrap",
            resource_type="user",
            resource_id=user.id,
            status="SUCCESS",
            details={"username": user.username, "role": "SUPER_ADMIN"},
        )
        print(f"SUCCESS: Super Admin account '{user.username}' created with Argon2id hash.")


if __name__ == "__main__":
    main()
