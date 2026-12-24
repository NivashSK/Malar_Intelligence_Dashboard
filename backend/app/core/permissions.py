"""RBAC roles, permission catalog, backend-enforced FastAPI dependencies, and branch scope helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.security import get_valid_session, verify_csrf
from app.db.app_db import get_app_db
from app.db.models import AppSetting, BranchConfig, User, UserSession
import json

# Complete permission catalog
PERMISSIONS: list[tuple[str, str, str, str]] = [
    ("dashboard.view", "dashboard", "View Dashboard", "Access executive retail dashboard and KPIs"),
    ("sales.view", "sales", "View Sales Reports", "Access daily/monthly/FY sales and transaction drill-downs"),
    ("inventory.view", "inventory", "View Stock Reports", "Access inventory flows, purchases, transfers, and ageing"),
    ("customers.view", "customers", "View Customer Info", "Access customer profiles and purchase history"),
    ("bills.retrieve", "bills", "Retrieve Bills", "Search and view original invoice details"),
    ("bills.print", "bills", "Print Duplicate Bills", "Generate A4 duplicate copy view and PDF"),
    ("comparisons.view", "comparisons", "View Comparisons", "Access MoM, YoY, FY, branch, and category comparisons"),
    ("reports.export", "exports", "Export Reports", "Download CSV and Excel exports"),
    ("users.manage", "users", "Manage Users", "Create, edit, deactivate users, assign roles/branches, reset passwords"),
    ("audit.view", "audit", "View Audit Logs", "Search and inspect application audit trail"),
    ("settings.manage", "settings", "Manage Settings", "Manage business info, branch mappings, session policies, and sync"),
]

ROLES: list[tuple[str, str, str, list[str]]] = [
    ("SUPER_ADMIN", "Super Admin", "Full unrestricted platform, user, settings, and audit control", [p[0] for p in PERMISSIONS]),
    (
        "ADMIN",
        "Administrator / Management",
        "Executive access across authorized showrooms, reports, duplicate bills, and exports",
        [
            "dashboard.view", "sales.view", "inventory.view", "customers.view",
            "bills.retrieve", "bills.print", "comparisons.view", "reports.export",
        ],
    ),
    (
        "BRANCH_MANAGER",
        "Branch Manager",
        "Showroom-scoped access to branch reports, inventory, customers, and bills",
        [
            "dashboard.view", "sales.view", "inventory.view", "customers.view",
            "bills.retrieve", "bills.print", "comparisons.view",
        ],
    ),
    (
        "STAFF",
        "Staff",
        "Assigned operational access (dashboard summary & bill lookup only by default)",
        ["dashboard.view", "bills.retrieve"],
    ),
]

DEFAULT_BRANCHES: list[dict] = [
    {
        "branch_code": "SILKS",
        "branch_name": "Silks Division (Main Showroom)",
        "division_group": "SILKS",
        "erp_locaid_csv": "1",
        "address": "Malar Silks Main Showroom",
        "is_sales_branch": True,
        "sort_order": 1,
    },
    {
        "branch_code": "MATCHING",
        "branch_name": "Matching Division (MCP 1st & Ground Floor)",
        "division_group": "MATCHING",
        "erp_locaid_csv": "3,4",
        "address": "Matching Centre Palace — First & Ground Floor",
        "is_sales_branch": True,
        "sort_order": 2,
    },
    {
        "branch_code": "THULASI_MALAR",
        "branch_name": "Thulasi Malar",
        "division_group": "THULASI_MALAR",
        "erp_locaid_csv": "5",
        "address": "62/33, Perundurai Road, Erode",
        "is_sales_branch": True,
        "sort_order": 3,
    },
    {
        "branch_code": "WAREHOUSE",
        "branch_name": "Godowns & Seasonal Stock (Locations 2, 6, 7, 8)",
        "division_group": "WAREHOUSE",
        "erp_locaid_csv": "2,6,7,8",
        "address": "Ashtalakshmi Godown / Hari Vallabi / Seasonal",
        "is_sales_branch": False,
        "sort_order": 4,
    },
]


@dataclass
class AuthContext:
    user: User
    session: UserSession
    permissions: set[str]
    allowed_branches: list[str]
    allowed_locaids: list[int]


def _get_inactivity_minutes(db: Session) -> int:
    s = db.query(AppSetting).filter(AppSetting.key == "session_policy").first()
    if s:
        try:
            data = json.loads(s.value_json)
            val = int(data.get("inactivity_timeout_minutes", 30))
            return max(5, min(val, 480))
        except Exception:
            pass
    return get_settings().inactivity_timeout_minutes


def compute_user_permissions(user: User) -> set[str]:
    perms = {rp.permission.code for rp in user.role.permissions if rp.permission}
    for ovr in user.extra_permissions:
        if ovr.permission:
            if ovr.granted:
                perms.add(ovr.permission.code)
            else:
                perms.discard(ovr.permission.code)
    return perms


def resolve_branch_locaids(db: Session, branch_codes: list[str]) -> list[int]:
    if not branch_codes:
        return []
    rows = db.query(BranchConfig).filter(BranchConfig.branch_code.in_(branch_codes)).all()
    locaids: set[int] = set()
    for r in rows:
        for part in r.erp_locaid_csv.split(","):
            part = part.strip()
            if part.isdigit():
                locaids.add(int(part))
    return sorted(locaids)


def build_auth_context(db: Session, user: User, session: UserSession) -> AuthContext:
    perms = compute_user_permissions(user)
    if user.all_branches or user.role.code == "SUPER_ADMIN":
        branches = [
            b.branch_code
            for b in db.query(BranchConfig).filter(BranchConfig.is_active == True, BranchConfig.is_sales_branch == True).order_by(BranchConfig.sort_order).all()  # noqa: E712
        ]
    else:
        branches = [ba.branch_code for ba in user.branch_access]
    locaids = resolve_branch_locaids(db, branches)
    return AuthContext(
        user=user,
        session=session,
        permissions=perms,
        allowed_branches=branches,
        allowed_locaids=locaids,
    )


def get_current_auth(request: Request, db: Session = Depends(get_app_db)) -> AuthContext:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            raw_token = auth_header[7:].strip()
    idle = _get_inactivity_minutes(db)
    sess = get_valid_session(db, raw_token, inactivity_minutes=idle, touch=True)
    if not sess:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required or session expired.")
    user = db.query(User).filter(User.id == sess.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account is inactive.")

    # CSRF check for state-changing requests authenticated via cookie
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.cookies.get(settings.session_cookie_name):
        csrf = request.headers.get("X-CSRF-Token")
        if not verify_csrf(sess.csrf_token, csrf):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or missing CSRF token.")

    return build_auth_context(db, user, sess)


def require_permission(perm_code: str) -> Callable[..., AuthContext]:
    def _dep(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if perm_code not in auth.permissions and auth.user.role.code != "SUPER_ADMIN":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: requires '{perm_code}'.",
            )
        return auth
    return _dep


def scope_locaids(db: Session, auth: AuthContext, requested_branch: str | None) -> list[int]:
    """Validate requested branch filter against user's authorized branch list; return ERP locaids."""
    if not requested_branch or requested_branch.upper() == "ALL":
        return auth.allowed_locaids
    req = requested_branch.upper().strip()
    if req not in auth.allowed_branches:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You are not authorized to access showroom '{requested_branch}'.",
        )
    return resolve_branch_locaids(db, [req])
