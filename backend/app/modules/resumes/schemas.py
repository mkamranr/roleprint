"""Resume content model — the single semantic document model shared by preview and exporters."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.profiles.schemas import DateStr, LinkIn, UrlStr

SectionType = Literal[
    "summary", "experience", "education", "projects", "skills", "certifications",
    "languages", "awards", "publications", "volunteering", "custom",
]

DEFAULT_TITLES: dict[str, str] = {
    "summary": "Professional Summary",
    "experience": "Experience",
    "education": "Education",
    "projects": "Projects",
    "skills": "Skills",
    "certifications": "Certifications",
    "languages": "Languages",
    "awards": "Awards",
    "publications": "Publications",
    "volunteering": "Volunteering",
    "custom": "Additional Information",
}


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ResumeItem(_M):
    """Unified entry. Field meaning by section type:

    experience: title=job title, subtitle=employer · education: title=qualification, subtitle=institution
    projects: title=name, subtitle=role · skills: title=name, subtitle=category
    certifications: title=name, subtitle=issuer · languages: title=language, subtitle=level
    """

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12], max_length=40)
    source_id: str = Field(default="", max_length=40)
    title: str = Field(default="", max_length=300)
    subtitle: str = Field(default="", max_length=300)
    location: str = Field(default="", max_length=200)
    start_date: DateStr = ""
    end_date: DateStr = ""
    is_current: bool = False
    text: str = Field(default="", max_length=3000)
    bullets: list[str] = Field(default_factory=list, max_length=30)
    technologies: list[str] = Field(default_factory=list, max_length=50)
    url: UrlStr = ""
    visible: bool = True

    @field_validator("bullets")
    @classmethod
    def _bullets(cls, v: list[str]) -> list[str]:
        return [b.strip()[:600] for b in v if b and b.strip()]


class ResumeSection(_M):
    id: str = Field(max_length=40)
    type: SectionType
    title: str = Field(max_length=80)
    visible: bool = True
    text: str = Field(default="", max_length=3000)
    items: list[ResumeItem] = Field(default_factory=list, max_length=100)


class ResumeHeader(_M):
    full_name: str = Field(default="", max_length=200)
    headline: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=320)
    phone: str = Field(default="", max_length=60)
    location: str = Field(default="", max_length=200)
    links: list[LinkIn] = Field(default_factory=list, max_length=10)


class ResumeContent(_M):
    header: ResumeHeader = Field(default_factory=ResumeHeader)
    sections: list[ResumeSection] = Field(default_factory=list, max_length=20)

    @field_validator("sections")
    @classmethod
    def _unique_ids(cls, v: list[ResumeSection]) -> list[ResumeSection]:
        ids = [s.id for s in v]
        if len(ids) != len(set(ids)):
            raise ValueError("Section ids must be unique.")
        return v


class ResumeStyle(_M):
    accent: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    font: Literal["sans", "serif"] | None = None
    density: Literal["normal", "compact", "spacious"] | None = None


class ResumeCreate(_M):
    title: str = Field(min_length=1, max_length=200)
    target_role: str = Field(default="", max_length=200)
    target_country: str = Field(default="", max_length=2)
    template_slug: str = Field(default="meridian", max_length=60)


class ResumePatch(_M):
    lock_version: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    target_role: str | None = Field(default=None, max_length=200)
    target_country: str | None = Field(default=None, max_length=2)
    template_slug: str | None = Field(default=None, max_length=60)
    status: Literal["active", "archived"] | None = None
    content: ResumeContent | None = None
    style: ResumeStyle | None = None


class VersionCreate(_M):
    change_summary: str = Field(default="", max_length=500)


class DuplicateIn(_M):
    title: str | None = Field(default=None, max_length=200)


class ResumeSummaryOut(BaseModel):
    id: uuid.UUID
    title: str
    target_role: str
    target_country: str
    template_slug: str
    status: str
    source_type: str
    latest_version_no: int
    lock_version: int
    created_at: datetime
    updated_at: datetime


class ResumeOut(ResumeSummaryOut):
    content: ResumeContent
    style: dict
    # Tailored resumes: the job analysis they were made for and how much of it this version covers.
    job_analysis_id: uuid.UUID | None = None
    job_match: dict | None = None


class VersionOut(BaseModel):
    id: uuid.UUID
    version_no: int
    source_type: str
    change_summary: str
    template_slug: str
    title: str
    created_at: datetime


class VersionDetailOut(VersionOut):
    content: ResumeContent
    style: dict
