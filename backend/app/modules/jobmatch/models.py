from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base, JSONType, Timestamps, UUIDPk


class JobAnalysis(UUIDPk, Timestamps, Base):
    """A saved job description, its rule-based analysis and the evidence match at analysis time."""

    __tablename__ = "job_analyses"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    company: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), default="", nullable=False)
    jd_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    analysis: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    result: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    # "Do you have this experience?" state: answers per requirement, answers kept for one tailored resume
    # only (never written to Career DNA) and the achievement lines added from answers.
    answers: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("applications.id", ondelete="SET NULL"), nullable=True
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True
    )
