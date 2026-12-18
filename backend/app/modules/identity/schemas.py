from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _check_password_strength(v: str) -> str:
    if v.isdigit() or v.isalpha():
        raise ValueError("Use a mix of letters and numbers or symbols.")
    return v


class RegisterIn(_Strict):
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)
    full_name: str = Field(default="", max_length=200)

    @field_validator("password")
    @classmethod
    def _strength(cls, v: str) -> str:
        return _check_password_strength(v)


class LoginIn(_Strict):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class ForgotPasswordIn(_Strict):
    email: EmailStr


class ResetPasswordIn(_Strict):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=10, max_length=200)

    @field_validator("password")
    @classmethod
    def _strength(cls, v: str) -> str:
        return _check_password_strength(v)


class VerifyEmailIn(_Strict):
    token: str = Field(min_length=10, max_length=200)


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    country_code: str
    career_stage: str
    role_family: str
    language: str
    ai_enabled: bool
    redact_contact_for_ai: bool


class SettingsPatch(_Strict):
    country_code: str | None = Field(default=None, max_length=2)
    career_stage: str | None = Field(default=None, max_length=40)
    role_family: str | None = Field(default=None, max_length=80)
    language: str | None = Field(default=None, max_length=10)
    ai_enabled: bool | None = None
    redact_contact_for_ai: bool | None = None
    complete_onboarding: bool | None = None
    full_name: str | None = Field(default=None, max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: str
    email_verified: bool
    onboarded: bool
    created_at: datetime


class MeOut(BaseModel):
    user: UserOut
    settings: SettingsOut
    csrf_token: str
    ai_available: bool


class DeleteAccountIn(_Strict):
    password: str = Field(min_length=1, max_length=200)
    confirm: str

    @field_validator("confirm")
    @classmethod
    def _confirm(cls, v: str) -> str:
        if v != "DELETE":
            raise ValueError('Type DELETE to confirm.')
        return v
