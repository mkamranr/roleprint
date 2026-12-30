"""Career DNA — the user's structured, reusable source of truth."""
from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.core.database import Base, JSONType, Timestamps, UUIDPk

# Dates are stored as "YYYY-MM" (or "YYYY") strings: resumes rarely need day precision
# and partial dates must be representable.
DATE_LEN = 7


class CareerProfile(UUIDPk, Timestamps, Base):
    __tablename__ = "career_profiles"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    full_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    headline: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    email: Mapped[str] = mapped_column(String(320), default="", nullable=False)
    phone: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    website: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    linkedin: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    github: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    links: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)


class ProfileEntry(UUIDPk, Timestamps):
    """Common columns for every ordered, user-owned profile entry."""

    @declared_attr
    def owner_id(cls) -> Mapped[uuid.UUID]:  # noqa: N805
        return mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)

    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Experience(ProfileEntry, Base):
    __tablename__ = "experiences"

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    employer: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    employment_type: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    start_date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    end_date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    technologies: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)

    bullets: Mapped[list["ExperienceBullet"]] = relationship(
        cascade="all, delete-orphan", order_by="ExperienceBullet.sort_order", lazy="selectin"
    )


class ExperienceBullet(UUIDPk, Timestamps, Base):
    __tablename__ = "experience_bullets"

    experience_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("experiences.id", ondelete="CASCADE"), index=True, nullable=False
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    metric: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Education(ProfileEntry, Base):
    __tablename__ = "education"

    institution: Mapped[str] = mapped_column(String(200), nullable=False)
    qualification: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    field_of_study: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    start_date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    end_date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    details: Mapped[str] = mapped_column(Text, default="", nullable=False)


class Project(ProfileEntry, Base):
    __tablename__ = "projects"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    technologies: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    start_date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    end_date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)


class Skill(ProfileEntry, Base):
    __tablename__ = "skills"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    proficiency: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    last_used: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    # Other names job ads use for this skill, comma separated ("GenAI, Gen AI"); Job Match looks for them too.
    aliases: Mapped[str] = mapped_column(String(255), default="", nullable=False)

    evidence: Mapped[list["SkillEvidence"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class SkillEvidence(UUIDPk, Timestamps, Base):
    """Links a skill to the experience or project that demonstrates it."""

    __tablename__ = "skill_evidence"

    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("skills.id", ondelete="CASCADE"), index=True, nullable=False
    )
    experience_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("experiences.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )


class Certification(ProfileEntry, Base):
    __tablename__ = "certifications"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    issuer: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    issue_date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    expiry_date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    credential_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)


class Language(ProfileEntry, Base):
    __tablename__ = "languages"

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    proficiency: Mapped[str] = mapped_column(String(40), default="", nullable=False)


class Award(ProfileEntry, Base):
    __tablename__ = "awards"

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    issuer: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)


class Publication(ProfileEntry, Base):
    __tablename__ = "publications"

    title: Mapped[str] = mapped_column(String(300), nullable=False)
    publisher: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    url: Mapped[str] = mapped_column(String(500), default="", nullable=False)


class Volunteering(ProfileEntry, Base):
    __tablename__ = "volunteering"

    role: Mapped[str] = mapped_column(String(200), nullable=False)
    organization: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    start_date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    end_date: Mapped[str] = mapped_column(String(DATE_LEN), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
