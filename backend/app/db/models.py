"""SQLAlchemy ORM models for MALAR_SILKS_APP (Auth, RBAC, Audit, Settings & Indexed Reporting Mart)."""

from __future__ import annotations

import datetime as dt
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.db.app_db import Base


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# AUTHENTICATION, RBAC & SECURITY
# ---------------------------------------------------------------------------

class Role(Base):
    __tablename__ = "app_roles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(80), nullable=False)
    description = Column(String(255), nullable=True)
    is_system = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    permissions = relationship("RolePermission", back_populates="role", cascade="all, delete-orphan")


class Permission(Base):
    __tablename__ = "app_permissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(60), unique=True, nullable=False, index=True)
    module = Column(String(40), nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(String(255), nullable=True)


class RolePermission(Base):
    __tablename__ = "app_role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_perm"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    role_id = Column(Integer, ForeignKey("app_roles.id", ondelete="CASCADE"), nullable=False)
    permission_id = Column(Integer, ForeignKey("app_permissions.id", ondelete="CASCADE"), nullable=False)

    role = relationship("Role", back_populates="permissions")
    permission = relationship("Permission")


class User(Base):
    __tablename__ = "app_users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role_id = Column(Integer, ForeignKey("app_roles.id"), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    must_change_password = Column(Boolean, default=False, nullable=False)
    all_branches = Column(Boolean, default=False, nullable=False)
    failed_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime, nullable=True)
    last_login_at = Column(DateTime, nullable=True)
    password_changed_at = Column(DateTime, default=_utcnow, nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    role = relationship("Role")
    branch_access = relationship("UserBranchAccess", back_populates="user", cascade="all, delete-orphan")
    extra_permissions = relationship("UserPermissionOverride", back_populates="user", cascade="all, delete-orphan")


class UserPermissionOverride(Base):
    __tablename__ = "app_user_permission_overrides"
    __table_args__ = (UniqueConstraint("user_id", "permission_id", name="uq_user_perm_ovr"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("app_users.id", ondelete="CASCADE"), nullable=False)
    permission_id = Column(Integer, ForeignKey("app_permissions.id", ondelete="CASCADE"), nullable=False)
    granted = Column(Boolean, default=True, nullable=False)

    user = relationship("User", back_populates="extra_permissions")
    permission = relationship("Permission")


class UserBranchAccess(Base):
    __tablename__ = "app_user_branch_access"
    __table_args__ = (UniqueConstraint("user_id", "branch_code", name="uq_user_branch"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("app_users.id", ondelete="CASCADE"), nullable=False)
    branch_code = Column(String(40), nullable=False)  # e.g., SILKS, MATCHING, THULASI_MALAR

    user = relationship("User", back_populates="branch_access")


class UserSession(Base):
    __tablename__ = "app_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    csrf_token = Column(String(64), nullable=False)
    user_id = Column(Integer, ForeignKey("app_users.id", ondelete="CASCADE"), nullable=False, index=True)
    ip_address = Column(String(64), nullable=True)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    last_activity_at = Column(DateTime, default=_utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    revoked_at = Column(DateTime, nullable=True)

    user = relationship("User")


class LoginAttempt(Base):
    __tablename__ = "app_login_attempts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    identifier = Column(String(120), nullable=False, index=True)
    ip_address = Column(String(64), nullable=True, index=True)
    success = Column(Boolean, nullable=False)
    reason = Column(String(120), nullable=True)
    attempted_at = Column(DateTime, default=_utcnow, nullable=False, index=True)


# ---------------------------------------------------------------------------
# APPEND-ONLY HASH-CHAINED AUDIT LOGS
# ---------------------------------------------------------------------------

class AuditLog(Base):
    __tablename__ = "app_audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=True, index=True)
    username = Column(String(64), nullable=True, index=True)
    action = Column(String(80), nullable=False, index=True)
    module = Column(String(50), nullable=False, index=True)
    resource_type = Column(String(60), nullable=True)
    resource_id = Column(String(120), nullable=True, index=True)
    status = Column(String(20), nullable=False, default="SUCCESS", index=True)
    details_json = Column(Text, nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False, index=True)
    prev_hash = Column(String(64), nullable=False, default="0" * 64)
    entry_hash = Column(String(64), nullable=False)


# ---------------------------------------------------------------------------
# APPLICATION SETTINGS & BRANCH DIVISION MAPPING
# ---------------------------------------------------------------------------

class BranchConfig(Base):
    __tablename__ = "app_branch_config"

    id = Column(Integer, primary_key=True, autoincrement=True)
    branch_code = Column(String(40), unique=True, nullable=False, index=True)
    branch_name = Column(String(100), nullable=False)
    division_group = Column(String(40), nullable=False)  # SILKS | MATCHING | OTHER | WAREHOUSE
    erp_locaid_csv = Column(String(80), nullable=False)  # e.g., "1", "3,4", "5"
    address = Column(String(255), nullable=True)
    phone = Column(String(60), nullable=True)
    gstin = Column(String(30), nullable=True)
    is_sales_branch = Column(Boolean, default=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    sort_order = Column(Integer, default=0, nullable=False)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key = Column(String(80), primary_key=True)
    category = Column(String(40), nullable=False, index=True)
    value_json = Column(Text, nullable=False)
    description = Column(String(255), nullable=True)
    updated_by = Column(String(64), nullable=True)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


# ---------------------------------------------------------------------------
# SEPARATE REPORTING MART TABLES (INDEXED, FAST, READ-ONLY SYNCED FROM ERP)
# ---------------------------------------------------------------------------

class RptSyncLog(Base):
    __tablename__ = "rpt_sync_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_name = Column(String(40), nullable=False, default="active")
    sync_type = Column(String(40), nullable=False)  # FULL | INCREMENTAL
    status = Column(String(20), nullable=False)  # RUNNING | SUCCESS | FAILED
    source_min_date = Column(Date, nullable=True)
    source_max_date = Column(Date, nullable=True)
    rows_processed = Column(Integer, default=0, nullable=False)
    duration_seconds = Column(Float, default=0.0, nullable=False)
    message = Column(Text, nullable=True)
    started_at = Column(DateTime, default=_utcnow, nullable=False)
    finished_at = Column(DateTime, nullable=True)


class RptDailySales(Base):
    __tablename__ = "rpt_daily_sales"
    __table_args__ = (
        Index("ix_rds_date_loc", "bill_date", "locaid"),
        Index("ix_rds_div_date", "division_code", "bill_date"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    bill_date = Column(Date, nullable=False, index=True)
    locaid = Column(Integer, nullable=False, index=True)
    division_code = Column(String(40), nullable=False, index=True)
    bill_type = Column(String(10), nullable=False)
    operation = Column(String(16), nullable=False)  # New | CANCEL
    bill_status = Column(String(8), nullable=False)  # P | R | C
    bill_count = Column(Integer, nullable=False, default=0)
    total_qty = Column(Float, nullable=False, default=0.0)
    gross_sales = Column(Float, nullable=False, default=0.0)
    discount_amt = Column(Float, nullable=False, default=0.0)
    subtotal_amt = Column(Float, nullable=False, default=0.0)
    net_sales = Column(Float, nullable=False, default=0.0)
    sgst_amt = Column(Float, nullable=False, default=0.0)
    cgst_amt = Column(Float, nullable=False, default=0.0)
    igst_amt = Column(Float, nullable=False, default=0.0)
    cash_amt = Column(Float, nullable=False, default=0.0)


class RptDailyItemSales(Base):
    __tablename__ = "rpt_daily_item_sales"
    __table_args__ = (
        Index("ix_rdis_month_loc_item", "year_month", "locaid", "item_code"),
        Index("ix_rdis_item_month", "item_code", "year_month"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    year_month = Column(String(7), nullable=False, index=True)  # YYYY-MM
    locaid = Column(Integer, nullable=False, index=True)
    division_code = Column(String(40), nullable=False, index=True)
    item_code = Column(Integer, nullable=False, index=True)
    item_name = Column(String(160), nullable=False)
    item_group = Column(String(40), nullable=False, index=True)  # Readymades/Apparel | Cutpiece/Matching | Other
    line_count = Column(Integer, nullable=False, default=0)
    total_qty = Column(Float, nullable=False, default=0.0)
    total_amount = Column(Float, nullable=False, default=0.0)
    total_discount = Column(Float, nullable=False, default=0.0)
    total_gst = Column(Float, nullable=False, default=0.0)


class RptDailyReturns(Base):
    __tablename__ = "rpt_daily_returns"
    __table_args__ = (Index("ix_rdr_date_loc", "return_date", "locaid"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    return_date = Column(Date, nullable=False, index=True)
    locaid = Column(Integer, nullable=False, index=True)
    division_code = Column(String(40), nullable=False)
    return_count = Column(Integer, nullable=False, default=0)
    return_amount = Column(Float, nullable=False, default=0.0)


class RptDailyPurchases(Base):
    __tablename__ = "rpt_daily_purchases"
    __table_args__ = (Index("ix_rdp_date_loc", "purchase_date", "locaid"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    purchase_date = Column(Date, nullable=False, index=True)
    locaid = Column(Integer, nullable=False, index=True)
    doc_type = Column(String(10), nullable=False, default="MRC")  # MRC | PR
    doc_count = Column(Integer, nullable=False, default=0)
    total_amount = Column(Float, nullable=False, default=0.0)


class RptDailyTransfers(Base):
    __tablename__ = "rpt_daily_transfers"
    __table_args__ = (Index("ix_rdt_date_src_dst", "transfer_date", "from_locaid", "to_locaid"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    transfer_date = Column(Date, nullable=False, index=True)
    prefix = Column(String(10), nullable=False)
    from_locaid = Column(Integer, nullable=False, index=True)
    to_locaid = Column(Integer, nullable=False, index=True)
    doc_count = Column(Integer, nullable=False, default=0)
    total_qty = Column(Float, nullable=False, default=0.0)
    total_amount = Column(Float, nullable=False, default=0.0)


class RptItemMovement(Base):
    __tablename__ = "rpt_item_movement"
    __table_args__ = (Index("ix_rim_item_loc", "item_code", "locaid"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    item_code = Column(Integer, nullable=False, index=True)
    item_name = Column(String(160), nullable=False)
    item_group = Column(String(40), nullable=False, index=True)
    locaid = Column(Integer, nullable=False, index=True)
    division_code = Column(String(40), nullable=False)
    purchased_qty = Column(Float, nullable=False, default=0.0)
    purchased_amt = Column(Float, nullable=False, default=0.0)
    purchase_ret_qty = Column(Float, nullable=False, default=0.0)
    transfer_in_qty = Column(Float, nullable=False, default=0.0)
    transfer_out_qty = Column(Float, nullable=False, default=0.0)
    sold_qty = Column(Float, nullable=False, default=0.0)
    sold_amt = Column(Float, nullable=False, default=0.0)
    sales_ret_qty = Column(Float, nullable=False, default=0.0)
    last_sold_month = Column(String(7), nullable=True)
    avg_monthly_sales_qty = Column(Float, nullable=False, default=0.0)
    net_flow_qty = Column(Float, nullable=False, default=0.0)
    velocity_class = Column(String(20), nullable=False, default="SLOW")  # FAST | MEDIUM | SLOW | DORMANT


class RptCustomerStats(Base):
    __tablename__ = "rpt_customer_stats"
    __table_args__ = (
        Index("ix_rcs_spend", "total_spend"),
        Index("ix_rcs_last_bill", "last_bill_date"),
        Index("ix_rcs_phone", "phone"),
    )

    cust_code = Column(Integer, primary_key=True)
    cust_name = Column(String(160), nullable=False, index=True)
    phone = Column(String(40), nullable=True)
    city = Column(String(80), nullable=True)
    email = Column(String(120), nullable=True)
    total_bills = Column(Integer, nullable=False, default=0)
    total_spend = Column(Float, nullable=False, default=0.0)
    avg_bill_value = Column(Float, nullable=False, default=0.0)
    first_bill_date = Column(Date, nullable=True)
    last_bill_date = Column(Date, nullable=True)
    primary_locaid = Column(Integer, nullable=True, index=True)
    primary_division = Column(String(40), nullable=True)
    is_repeat = Column(Boolean, nullable=False, default=False, index=True)
    is_walkin = Column(Boolean, nullable=False, default=False)
    registered_at = Column(DateTime, nullable=True)


class RptSalesmanMonthly(Base):
    __tablename__ = "rpt_salesman_monthly"
    __table_args__ = (Index("ix_rsm_month_rep", "year_month", "rep_code"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    year_month = Column(String(7), nullable=False, index=True)
    locaid = Column(Integer, nullable=False)
    division_code = Column(String(40), nullable=False)
    rep_code = Column(Integer, nullable=False, index=True)
    rep_name = Column(String(120), nullable=False)
    bill_count = Column(Integer, nullable=False, default=0)
    total_sales = Column(Float, nullable=False, default=0.0)
