"""Health & data freshness endpoint (never exposes connection strings or secrets)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.app_db import get_app_db
from app.db.erp_db import erp_db
from app.services.analytics import get_data_freshness

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
def health(db: Session = Depends(get_app_db)):
    erp_status = erp_db.check_health("active")
    freshness = get_data_freshness(db)
    return {
        "status": "ok" if erp_status["status"] == "online" else "degraded",
        "app_db": "online",
        "erp_source": {"status": erp_status["status"], "read_only": True},
        "freshness": freshness,
    }
