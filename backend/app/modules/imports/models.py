from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base, JSONType, Timestamps, UUIDPk


class ResumeImport(UUIDPk, Timestamps, Base):
    """An uploaded legacy resume and its conservative parse result, awaiting user review."""

    __tablename__ = "resume_imports"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # parsed|failed|confirmed|discarded
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # pdf|docx|txt
    storage_key: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    display_filename: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    parsed: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    error_code: Mapped[str] = mapped_column(String(40), default="", nullable=False)
