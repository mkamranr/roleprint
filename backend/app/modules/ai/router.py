import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.ai import service
from app.modules.identity.deps import current_user, require_admin
from app.modules.identity.models import User

router = APIRouter(prefix="/ai", tags=["ai"])
admin_router = APIRouter(prefix="/admin/ai", tags=["admin"])


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Kind = Literal["openai_compatible", "anthropic"]
Reasoning = Literal["auto", "off", "low", "medium", "high"]


class ProviderIn(_M):
    label: str = Field(min_length=1, max_length=80)
    kind: Kind
    base_url: str = Field(min_length=8, max_length=500)
    model: str = Field(min_length=1, max_length=200)
    api_key: Optional[str] = Field(default=None, max_length=500)
    timeout_seconds: int = Field(default=60, ge=5, le=300)
    max_output_tokens: int = Field(default=1500, ge=100, le=8000)
    temperature: float = Field(default=0.2, ge=0, le=1.5)
    json_mode: bool = True
    reasoning: Reasoning = "auto"
    enabled: bool = True


class ProviderPatch(_M):
    label: Optional[str] = Field(default=None, min_length=1, max_length=80)
    kind: Optional[Kind] = None
    base_url: Optional[str] = Field(default=None, min_length=8, max_length=500)
    model: Optional[str] = Field(default=None, min_length=1, max_length=200)
    api_key: Optional[str] = Field(default=None, max_length=500)
    timeout_seconds: Optional[int] = Field(default=None, ge=5, le=300)
    max_output_tokens: Optional[int] = Field(default=None, ge=100, le=8000)
    temperature: Optional[float] = Field(default=None, ge=0, le=1.5)
    json_mode: Optional[bool] = None
    reasoning: Optional[Reasoning] = None
    enabled: Optional[bool] = None


class PreferencesIn(_M):
    provider_ref: Optional[str] = Field(default=None, max_length=60)
    enabled: Optional[bool] = None
    redact_contact: Optional[bool] = None


class ConsentIn(_M):
    provider_ref: str = Field(max_length=60)


class ActionIn(_M):
    resume_id: Optional[uuid.UUID] = None
    section_id: Optional[str] = Field(default=None, max_length=40)
    item_id: Optional[str] = Field(default=None, max_length=40)
    job_analysis_id: Optional[uuid.UUID] = None
    cover_letter_id: Optional[uuid.UUID] = None
    country_code: Optional[str] = Field(default=None, min_length=2, max_length=2)
    # gap_bullet: which job-match question, which role/project ("exp:<id>" / "proj:<id>") and the user's draft.
    question_key: Optional[str] = Field(default=None, max_length=20)
    where: Optional[str] = Field(default=None, max_length=60)
    draft: Optional[str] = Field(default=None, max_length=300)


Action = Literal["summary", "bullets", "tailor", "country", "cover_letter", "interview", "gap_bullet"]


class ResumeChange(_M):
    section_id: str = Field(max_length=40)
    item_id: str = Field(default="", max_length=40)
    index: int = Field(default=-1, ge=-1, le=29)
    original: str = Field(max_length=3000)
    text: str = Field(min_length=1, max_length=3000)


class ApplyResumeIn(_M):
    lock_version: int
    action: Literal["summary", "bullets", "tailor"]
    changes: list[ResumeChange] = Field(min_length=1, max_length=30)
    confirm_flagged: bool = False


class LetterChange(_M):
    index: int = Field(ge=0, le=9)
    original: str = Field(max_length=3000)
    text: str = Field(min_length=1, max_length=3000)


class ApplyLetterIn(_M):
    lock_version: int
    changes: list[LetterChange] = Field(min_length=1, max_length=10)
    confirm_flagged: bool = False


class PolicyPatch(_M):
    enabled: Optional[bool] = None
    allow_user_providers: Optional[bool] = None
    user_daily_limit: Optional[int] = Field(default=None, ge=0, le=10000)
    global_daily_limit: Optional[int] = Field(default=None, ge=0, le=1000000)


# ---------------------------------------------------------------- user
@router.get("/status")
def ai_status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.status(db, user)


@router.patch("/preferences")
def ai_preferences(body: PreferencesIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.update_preferences(db, user, body.model_dump(exclude_unset=True))


@router.post("/consent")
def ai_consent(body: ConsentIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.give_consent(db, user, body.provider_ref)


@router.delete("/consent")
def ai_withdraw(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.withdraw_consent(db, user)


@router.get("/providers")
def my_providers(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [service.provider_out(p) for p in service.list_providers(db, scope="user", owner_id=user.id)]


@router.post("/providers", status_code=status.HTTP_201_CREATED)
def add_my_provider(body: ProviderIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.provider_out(service.save_provider(db, user, body.model_dump(), scope="user"))


@router.patch("/providers/{provider_id}")
def edit_my_provider(provider_id: uuid.UUID, body: ProviderPatch, user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    return service.provider_out(service.save_provider(db, user, data, scope="user", provider_id=provider_id))


@router.delete("/providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_provider(provider_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service.delete_provider(db, user, provider_id, scope="user")


@router.post("/providers/{provider_id}/test")
def test_my_provider(provider_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.test_provider(db, user, provider_id, scope="user")


@router.post("/preview/{action}")
def preview_action(action: Action, body: ActionIn, user: User = Depends(current_user),
                   db: Session = Depends(get_db)):
    return service.preview(db, user, action, body.model_dump(exclude_none=True))


@router.post("/actions/{action}")
def run_action(action: Action, body: ActionIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.run(db, user, action, body.model_dump(exclude_none=True))


@router.post("/apply/resume/{resume_id}")
def apply_resume(resume_id: uuid.UUID, body: ApplyResumeIn, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    return service.apply_to_resume(db, user, resume_id, body.model_dump())


@router.post("/apply/cover-letter/{letter_id}")
def apply_letter(letter_id: uuid.UUID, body: ApplyLetterIn, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    return service.apply_to_letter(db, user, letter_id, body.model_dump())


# ---------------------------------------------------------------- admin
@admin_router.get("/policy")
def get_policy(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = service.get_policy(db)
    db.commit()
    return service.policy_out(p)


@admin_router.patch("/policy")
def patch_policy(body: PolicyPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return service.policy_out(service.update_policy(db, admin, body.model_dump(exclude_unset=True)))


@admin_router.get("/providers")
def list_global(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [service.provider_out(p) for p in service.list_providers(db, scope="global")]


@admin_router.post("/providers", status_code=status.HTTP_201_CREATED)
def add_global(body: ProviderIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return service.provider_out(service.save_provider(db, admin, body.model_dump(), scope="global"))


@admin_router.patch("/providers/{provider_id}")
def edit_global(provider_id: uuid.UUID, body: ProviderPatch, admin: User = Depends(require_admin),
                db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    return service.provider_out(service.save_provider(db, admin, data, scope="global", provider_id=provider_id))


@admin_router.delete("/providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_global(provider_id: uuid.UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    service.delete_provider(db, admin, provider_id, scope="global")


@admin_router.post("/providers/{provider_id}/test")
def test_global(provider_id: uuid.UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return service.test_provider(db, admin, provider_id, scope="global")


@admin_router.get("/usage")
def usage(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return service.usage_summary(db)
