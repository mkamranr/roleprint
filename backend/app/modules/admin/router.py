from __future__ import annotations

import platform

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.modules.audit.models import AuditLog
from app.modules.documents import storage
from app.modules.identity.deps import require_admin
from app.modules.identity.models import User

router = APIRouter(prefix="/admin", tags=["admin"])


def migration_state(db: Session) -> str:
    try:
        return db.execute(text("SELECT version_num FROM alembic_version")).scalar() or "none"
    except Exception:
        db.rollback()
        return "not initialized"


@router.get("/diagnostics")
def diagnostics(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    s = get_settings()
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "app_version": s.app_version,
        "python_version": platform.python_version(),
        "environment": s.app_env,
        "database": {"ok": db_ok, "engine": "sqlite" if s.is_sqlite else "postgresql"},
        "migration": migration_state(db),
        "storage_writable": storage.is_writable(),
        "queue": {"enabled": s.queue_enabled},
        "smtp_configured": bool(s.smtp_host),
        "ai_enabled": s.ai_enabled,
        "users": db.scalar(select(func.count()).select_from(User)),
    }


@router.get("/analytics")
def analytics(_: User = Depends(require_admin), db: Session = Depends(get_db), days: int = 30):
    from app.modules.analytics.models import summary

    return summary(db, max(1, min(days, 365))) | {"enabled": get_settings().analytics_enabled}


@router.get("/audit-logs")
def audit_logs(_: User = Depends(require_admin), db: Session = Depends(get_db), limit: int = 100):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 500)))
    return [
        {"id": r.id, "actor_id": r.actor_id, "action": r.action, "entity_type": r.entity_type,
         "entity_id": r.entity_id, "meta": r.meta, "created_at": r.created_at}
        for r in rows
    ]
