from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.modules.ai import service as ai_service
from app.modules.ai.models import AIUsage
from app.modules.identity import service
from app.modules.identity.deps import AuthContext, client_key, current_user, get_auth
from app.modules.identity.models import User, UserSession, UserSettings
from app.modules.identity.schemas import (
    DeleteAccountIn,
    ForgotPasswordIn,
    LoginIn,
    MeOut,
    RegisterIn,
    ResetPasswordIn,
    SettingsOut,
    SettingsPatch,
    UserOut,
    VerifyEmailIn,
)

auth_router = APIRouter(prefix="/auth", tags=["auth"])
me_router = APIRouter(tags=["account"])


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        email_verified=user.email_verified_at is not None,
        onboarded=user.onboarded_at is not None,
        created_at=user.created_at,
    )


def _ensure_settings(db: Session, user: User) -> UserSettings:
    if user.settings is None:
        user.settings = UserSettings()
        db.flush()
    return user.settings


def _me(db: Session, user: User, sess: UserSession) -> MeOut:
    return MeOut(
        user=_user_out(user),
        settings=SettingsOut.model_validate(_ensure_settings(db, user)),
        csrf_token=sess.csrf_token,
        ai_available=ai_service.ai_active(db),
    )


def _set_auth_cookies(response: Response, raw_token: str, sess: UserSession) -> None:
    s = get_settings()
    max_age = s.session_ttl_hours * 3600
    response.set_cookie(
        s.session_cookie_name, raw_token, max_age=max_age, httponly=True, secure=s.cookie_secure,
        samesite="lax", path="/",
    )
    response.set_cookie(
        s.csrf_cookie_name, sess.csrf_token, max_age=max_age, httponly=False, secure=s.cookie_secure,
        samesite="lax", path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(s.session_cookie_name, path="/")
    response.delete_cookie(s.csrf_cookie_name, path="/")


@auth_router.post("/register", response_model=MeOut, status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = service.register(db, body.email, body.password, body.full_name)
    raw, sess = service.create_session(db, user, request.headers.get("user-agent", ""))
    _set_auth_cookies(response, raw, sess)
    return _me(db, user, sess)


@auth_router.post("/login", response_model=MeOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = service.authenticate(db, body.email, body.password, client_key(request))
    raw, sess = service.create_session(db, user, request.headers.get("user-agent", ""))
    _set_auth_cookies(response, raw, sess)
    return _me(db, user, sess)


@auth_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    service.revoke_session(db, ctx.session)
    _clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@auth_router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(response: Response, ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    service.revoke_all_sessions(db, ctx.user.id)
    _clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@auth_router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(body: ForgotPasswordIn, request: Request, db: Session = Depends(get_db)):
    service.request_password_reset(db, body.email, client_key(request))
    return {"message": "If an account exists for this email, a reset link has been sent."}


@auth_router.post("/reset-password")
def reset_password(body: ResetPasswordIn, db: Session = Depends(get_db)):
    service.reset_password(db, body.token, body.password)
    return {"message": "Your password has been updated. Please sign in."}


@auth_router.post("/verify-email")
def verify_email(body: VerifyEmailIn, db: Session = Depends(get_db)):
    service.verify_email(db, body.token)
    return {"message": "Email verified."}


@auth_router.post("/resend-verification", status_code=status.HTTP_202_ACCEPTED)
def resend_verification(user: User = Depends(current_user), db: Session = Depends(get_db)):
    service.resend_verification(db, user)
    return {"message": "Verification email sent."}


@me_router.get("/me", response_model=MeOut)
def me(ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    return _me(db, ctx.user, ctx.session)


@me_router.get("/settings", response_model=SettingsOut)
def get_user_settings(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return SettingsOut.model_validate(_ensure_settings(db, user))


@me_router.patch("/settings", response_model=MeOut)
def patch_settings(body: SettingsPatch, ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    user = ctx.user
    st = _ensure_settings(db, user)
    data = body.model_dump(exclude_unset=True)
    if data.pop("complete_onboarding", None):
        user.onboarded_at = user.onboarded_at or datetime.now(timezone.utc)
    if "full_name" in data:
        user.full_name = data.pop("full_name") or ""
    if "country_code" in data and data["country_code"] is not None:
        data["country_code"] = data["country_code"].upper()
    if data.get("ai_enabled") and not ai_service.ai_active(db):
        data["ai_enabled"] = False  # AI cannot be enabled per-user while globally disabled
    for k, v in data.items():
        if v is not None:
            setattr(st, k, v)
    db.commit()
    return _me(db, user, ctx.session)


@me_router.get("/account/export")
def export_account(user: User = Depends(current_user), db: Session = Depends(get_db)):
    from app.modules.profiles.service import export_profile_json
    from app.modules.resumes.service import export_resumes_json
    from app.modules.imports.service import export_imports_json
    from app.modules.jobmatch.service import export_analyses_json
    from app.modules.coverletters.service import export_letters_json
    from app.modules.applications.models import Application

    return {
        "format": "roleprint.account.v1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "account": {"email": user.email, "full_name": user.full_name, "created_at": user.created_at.isoformat()},
        "settings": SettingsOut.model_validate(_ensure_settings(db, user)).model_dump(),
        "profile": export_profile_json(db, user.id),
        "resumes": export_resumes_json(db, user.id),
        "imports": export_imports_json(db, user.id),
        "job_analyses": export_analyses_json(db, user.id),
        "cover_letters": export_letters_json(db, user.id),
        "ai": {
            "providers": [ai_service.provider_out(p) for p in ai_service.list_providers(db, scope="user", owner_id=user.id)],
            "usage": [{"action": u.action, "status": u.status, "provider_kind": u.provider_kind, "model": u.model,
                       "created_at": u.created_at.isoformat()}
                      for u in db.scalars(select(AIUsage).where(AIUsage.owner_id == user.id))],
        },
        "applications": [
            {"company": a.company, "role": a.role, "country_code": a.country_code, "status": a.status,
             "applied_on": a.applied_on, "job_description": a.job_description, "notes": a.notes,
             "status_history": a.status_history, "created_at": a.created_at.isoformat()}
            for a in db.scalars(select(Application).where(Application.owner_id == user.id))
        ],
    }


@me_router.post("/account/delete", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    body: DeleteAccountIn, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    service.delete_account(db, user, body.password)
    _clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
