from __future__ import annotations

import re
import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

_DATE_RE = re.compile(r"^(\d{4}(-(0[1-9]|1[0-2]))?)?$")


def _date(v: str) -> str:
    if not _DATE_RE.match(v):
        raise ValueError("Use YYYY or YYYY-MM.")
    return v


def _url(v: str) -> str:
    if v and not re.match(r"^https?://", v, re.I):
        # Accept bare domains like "github.com/alex" but never javascript:/data: schemes.
        if ":" in v.split("/")[0]:
            raise ValueError("Links must start with http:// or https://")
        v = "https://" + v
    return v


def _tags(v: list[str]) -> list[str]:
    seen: list[str] = []
    for t in v:
        t = t.strip()
        if t and t.lower() not in {s.lower() for s in seen}:
            seen.append(t[:80])
    return seen[:50]


def _aliases(v: str) -> str:
    """'GenAI,  Gen AI ,genai' -> 'GenAI, Gen AI' (comma separated, de-duplicated, no markup)."""
    out: list[str] = []
    for a in re.split(r"[,;\n]", v.replace("<", " ").replace(">", " ")):
        a = re.sub(r"\s+", " ", a).strip()[:60]
        if len(a) >= 2 and a.lower() not in {x.lower() for x in out}:
            out.append(a)
    return ", ".join(out)[:255]


DateStr = Annotated[str, Field(max_length=7), AfterValidator(_date)]
UrlStr = Annotated[str, Field(max_length=500), AfterValidator(_url)]
Tags = Annotated[list[str], Field(default_factory=list), AfterValidator(_tags)]


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LinkIn(_In):
    label: str = Field(max_length=60)
    url: UrlStr


class ProfilePatch(_In):
    full_name: str | None = Field(default=None, max_length=200)
    headline: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=3000)
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=60)
    location: str | None = Field(default=None, max_length=200)
    website: UrlStr | None = None
    linkedin: UrlStr | None = None
    github: UrlStr | None = None
    links: list[LinkIn] | None = Field(default=None, max_length=10)


class _DateRange(_In):
    @model_validator(mode="after")
    def _order(self):
        start = getattr(self, "start_date", "")
        end = getattr(self, "end_date", "")
        if start and end and end < start:
            raise ValueError("End date cannot be before start date.")
        return self


class BulletIn(_In):
    id: uuid.UUID | None = None
    text: str = Field(min_length=1, max_length=600)
    evidence_note: str = Field(default="", max_length=1000)
    metric: str = Field(default="", max_length=200)


class ExperienceIn(_DateRange):
    title: str = Field(min_length=1, max_length=200)
    employer: str = Field(min_length=1, max_length=200)
    location: str = Field(default="", max_length=200)
    employment_type: str = Field(default="", max_length=40)
    start_date: DateStr = ""
    end_date: DateStr = ""
    is_current: bool = False
    description: str = Field(default="", max_length=2000)
    technologies: Tags
    bullets: list[BulletIn] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def _current(self):
        if self.is_current:
            self.end_date = ""
        return self


class EducationIn(_DateRange):
    institution: str = Field(min_length=1, max_length=200)
    qualification: str = Field(default="", max_length=200)
    field_of_study: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=200)
    start_date: DateStr = ""
    end_date: DateStr = ""
    details: str = Field(default="", max_length=2000)


class ProjectIn(_DateRange):
    name: str = Field(min_length=1, max_length=200)
    role: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=2000)
    technologies: Tags
    url: UrlStr = ""
    start_date: DateStr = ""
    end_date: DateStr = ""


class SkillIn(_In):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="", max_length=80)
    proficiency: str = Field(default="", pattern=r"^(|beginner|intermediate|advanced|expert)$")
    last_used: DateStr = ""
    aliases: Annotated[str, Field(default="", max_length=255), AfterValidator(_aliases)] = ""
    evidence_experience_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    evidence_project_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)


class CertificationIn(_In):
    name: str = Field(min_length=1, max_length=200)
    issuer: str = Field(default="", max_length=200)
    issue_date: DateStr = ""
    expiry_date: DateStr = ""
    credential_url: UrlStr = ""


class LanguageIn(_In):
    name: str = Field(min_length=1, max_length=80)
    proficiency: str = Field(default="", max_length=40)


class AwardIn(_In):
    title: str = Field(min_length=1, max_length=200)
    issuer: str = Field(default="", max_length=200)
    date: DateStr = ""
    description: str = Field(default="", max_length=1000)


class PublicationIn(_In):
    title: str = Field(min_length=1, max_length=300)
    publisher: str = Field(default="", max_length=200)
    date: DateStr = ""
    url: UrlStr = ""


class VolunteeringIn(_DateRange):
    role: str = Field(min_length=1, max_length=200)
    organization: str = Field(default="", max_length=200)
    start_date: DateStr = ""
    end_date: DateStr = ""
    description: str = Field(default="", max_length=1000)


class ReorderIn(_In):
    ids: list[uuid.UUID] = Field(max_length=200)


class DeleteSelectedIn(_In):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=500)


class ProfileImportIn(BaseModel):
    """Structured Career DNA JSON (as produced by GET /profile/export)."""

    model_config = ConfigDict(extra="ignore")

    format: str = Field(pattern=r"^roleprint\.profile\.v1$")
    profile: ProfilePatch = Field(default_factory=ProfilePatch)
    experiences: list[ExperienceIn] = Field(default_factory=list, max_length=100)
    education: list[EducationIn] = Field(default_factory=list, max_length=50)
    projects: list[ProjectIn] = Field(default_factory=list, max_length=100)
    skills: list[SkillIn] = Field(default_factory=list, max_length=200)
    certifications: list[CertificationIn] = Field(default_factory=list, max_length=100)
    languages: list[LanguageIn] = Field(default_factory=list, max_length=30)
    awards: list[AwardIn] = Field(default_factory=list, max_length=50)
    publications: list[PublicationIn] = Field(default_factory=list, max_length=100)
    volunteering: list[VolunteeringIn] = Field(default_factory=list, max_length=50)
