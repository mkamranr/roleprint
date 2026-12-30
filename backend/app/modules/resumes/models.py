from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base, JSONType, Timestamps, UUIDPk


class Resume(UUIDPk, Timestamps, Base):
    """A resume's mutable working copy. History lives in immutable ResumeVersion rows."""

    __tablename__ = "resumes"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    target_role: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    target_country: Mapped[str] = mapped_column(String(2), default="", nullable=False)
    template_slug: Mapped[str] = mapped_column(String(60), nullable=False)
    template_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)  # active | archived
    source_type: Mapped[str] = mapped_column(String(30), default="profile", nullable=False)
    content: Mapped[dict] = mapped_column(JSONType, nullable=False)
    style: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    lock_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    latest_version_no: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # The job analysis a tailored resume was made for (no FK: job_analyses already points here; cleared when the
    # analysis is deleted) and the job-match answers used for this resume only, re-applied on refresh.
    job_analysis_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True, nullable=True)
    job_answers: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)


class ResumeVersion(UUIDPk, Timestamps, Base):
    """Immutable numbered snapshot. Never updated after insert."""

    __tablename__ = "resume_versions"
    __table_args__ = (UniqueConstraint("resume_id", "version_no", name="uq_resume_versions_resume_no"),)

    resume_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("resumes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    # profile | imported | tailored | country | manual | duplicated | restored | export
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    change_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    template_slug: Mapped[str] = mapped_column(String(60), nullable=False)
    template_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    target_role: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    target_country: Mapped[str] = mapped_column(String(2), default="", nullable=False)
    content: Mapped[dict] = mapped_column(JSONType, nullable=False)
    style: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
