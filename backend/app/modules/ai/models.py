from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.core.database import Base, Timestamps, UUIDPk


class AIProvider(UUIDPk, Timestamps, Base):
    """A configured model endpoint. scope=global is managed by admins and offered to every user;
    scope=user belongs to one user (their own key or their own local model)."""

    __tablename__ = "ai_providers"

    scope: Mapped[str] = mapped_column(String(10), nullable=False)  # global | user
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)  # openai_compatible | anthropic
    base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    model: Mapped[str] = mapped_column(String(200), nullable=False)
    api_key_enc: Mapped[str] = mapped_column(Text, default="", nullable=False)
    api_key_hint: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    max_output_tokens: Mapped[int] = mapped_column(Integer, default=1500, nullable=False)
    temperature: Mapped[float] = mapped_column(Float, default=0.2, nullable=False)
    json_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Reasoning / thinking level: auto | off | low | medium | high (see providers.REASONING_LEVELS).
    reasoning: Mapped[str] = mapped_column(String(10), default="auto", server_default="auto", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AIPolicy(UUIDPk, Timestamps, Base):
    """Installation-wide AI policy (single row), editable by admins. AI_ENABLED in the environment still
    has to be true for any AI call to happen."""

    __tablename__ = "ai_policy"

    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_user_providers: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    user_daily_limit: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    global_daily_limit: Mapped[int] = mapped_column(Integer, default=2000, nullable=False)


class AIUsage(UUIDPk, Timestamps, Base):
    """One AI request. Metadata only — prompts, outputs and keys are never stored."""

    __tablename__ = "ai_usage"
    __table_args__ = (Index("ix_ai_usage_created_at", "created_at"),)

    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    provider_ref: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    provider_kind: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    model: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # ok | error code
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
