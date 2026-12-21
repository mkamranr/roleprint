from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Sender(_M):
    full_name: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=320)
    phone: str = Field(default="", max_length=60)
    location: str = Field(default="", max_length=200)


class Recipient(_M):
    name: str = Field(default="", max_length=200)
    title: str = Field(default="", max_length=200)
    company: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=300)


class CoverLetterContent(_M):
    sender: Sender = Field(default_factory=Sender)
    date: str = Field(default="", max_length=40)
    recipient: Recipient = Field(default_factory=Recipient)
    greeting: str = Field(default="Dear Hiring Manager,", max_length=200)
    paragraphs: list[str] = Field(default_factory=list, max_length=10)
    closing: str = Field(default="Kind regards,", max_length=100)
    signature: str = Field(default="", max_length=200)

    @field_validator("paragraphs")
    @classmethod
    def _paragraphs(cls, v: list[str]) -> list[str]:
        for p in v:
            if len(p) > 3000:
                raise ValueError("Each paragraph can be at most 3000 characters.")
        return v


class CoverLetterCreate(_M):
    title: str = Field(default="", max_length=200)
    application_id: uuid.UUID | None = None
    job_analysis_id: uuid.UUID | None = None
    resume_id: uuid.UUID | None = None
    template_slug: str = Field(default="meridian", max_length=60)
    starter: bool = True  # build a starter draft from Career DNA facts; False = blank letter


class CoverLetterPatch(_M):
    lock_version: int
    title: str | None = Field(default=None, min_length=1, max_length=200)
    template_slug: str | None = Field(default=None, max_length=60)
    country_code: str | None = Field(default=None, max_length=2)
    resume_id: uuid.UUID | None = None
    content: CoverLetterContent | None = None
