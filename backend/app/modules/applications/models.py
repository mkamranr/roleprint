from __future__ import annotations

import uuid

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base, Timestamps, UUIDPk

APPLICATION_STATUSES = ("planned", "applied", "in_review", "shortlisted", "interview", "offer", "rejected", "archived")


class Application(UUIDPk, Timestamps, Base):
    """An application and its pack: resume (+ pinned version), job description snapshot, cover letters,
    job analyses (linked from their side), country, notes and status history."""

    __tablename__ = "applications"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("resumes.id", ondelete="SET NULL"))
    # The exact immutable resume version sent, pinned by the user (spec §2.7).
    resume_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("resume_versions.id", ondelete="SET NULL")
    )
    company: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(200), nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="planned", nullable=False)
    applied_on: Mapped[str] = mapped_column(String(10), default="", nullable=False)  # YYYY-MM-DD
    job_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status_history: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # [{status, at}]
