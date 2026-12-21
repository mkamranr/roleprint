from __future__ import annotations

import uuid

from sqlalchemy import JSON, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base, Timestamps, UUIDPk


class CoverLetter(UUIDPk, Timestamps, Base):
    """A cover letter document. Optionally linked to an application, the resume sent with it and a job analysis."""

    __tablename__ = "cover_letters"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("applications.id", ondelete="SET NULL"), index=True
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("resumes.id", ondelete="SET NULL"))
    job_analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("job_analyses.id", ondelete="SET NULL")
    )
    template_slug: Mapped[str] = mapped_column(String(60), default="meridian", nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), default="", nullable=False)
    content: Mapped[dict] = mapped_column(JSON, nullable=False)
    # Career DNA facts used by the starter draft, so the editor can show where each sentence came from.
    sources: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    lock_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
