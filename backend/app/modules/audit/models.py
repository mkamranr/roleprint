from __future__ import annotations

import uuid

from sqlalchemy import String
from sqlalchemy.orm import Mapped, Session, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base, JSONType, Timestamps, UUIDPk

_SENSITIVE_KEYS = {"password", "token", "email", "phone", "content", "summary", "api_key"}


class AuditLog(UUIDPk, Timestamps, Base):
    __tablename__ = "audit_logs"

    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    action: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    meta: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


def record_audit(
    db: Session,
    action: str,
    *,
    actor_id: uuid.UUID | None = None,
    entity_type: str = "",
    entity_id: str | uuid.UUID = "",
    meta: dict | None = None,
) -> None:
    """Add an audit event to the current transaction with sensitive keys redacted."""
    clean = {k: ("[redacted]" if k.lower() in _SENSITIVE_KEYS else v) for k, v in (meta or {}).items()}
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            meta=clean,
        )
    )
    from app.modules.analytics.models import count_event  # local import avoids a cycle

    count_event(db, action)
