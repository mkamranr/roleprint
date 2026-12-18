from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, Conflict, RateLimited, Unauthorized
from app.core.security import hash_password, hash_token, new_token, rate_limiter, verify_password
from app.modules.audit.models import record_audit
from app.modules.identity.email import send_email
from app.modules.identity.models import AuthToken, User, UserSession, UserSettings

VERIFY_TTL = timedelta(hours=48)
RESET_TTL = timedelta(minutes=30)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    # SQLite returns naive datetimes; treat them as UTC.
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def register(db: Session, email: str, password: str, full_name: str) -> User:
    email = normalize_email(email)
    if db.scalar(select(User).where(User.email == email)):
        raise Conflict("An account with this email already exists.", code="email_taken")
    user = User(email=email, password_hash=hash_password(password), full_name=full_name.strip())
    user.settings = UserSettings()
    db.add(user)
    db.flush()
    _issue_verification(db, user)
    record_audit(db, "auth.register", actor_id=user.id, entity_type="user", entity_id=user.id)
    db.commit()
    return user


def _issue_token(db: Session, user: User, purpose: str, ttl: timedelta) -> str:
    raw = new_token()
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=hash_token(raw), expires_at=_now() + ttl))
    return raw


def _issue_verification(db: Session, user: User) -> None:
    raw = _issue_token(db, user, "verify_email", VERIFY_TTL)
    link = f"{get_settings().public_base_url}/verify-email?token={raw}"
    send_email(
        user.email,
        "Verify your Roleprint email",
        f"Welcome to Roleprint. Confirm your email address:\n\n{link}\n\nThis link expires in 48 hours.",
        dev_link=link,
    )


def authenticate(db: Session, email: str, password: str, client_key: str) -> User:
    email = normalize_email(email)
    limit = get_settings().login_rate_limit_per_minute
    if not rate_limiter.hit(f"login:{email}", limit) or not rate_limiter.hit(f"login-ip:{client_key}", limit * 3):
        raise RateLimited("Too many sign-in attempts. Please wait a minute and try again.")
    user = db.scalar(select(User).where(User.email == email))
    if not user or user.status != "active" or not verify_password(password, user.password_hash):
        raise Unauthorized("Email or password is incorrect.", code="invalid_credentials")
    user.last_login_at = _now()
    return user


def create_session(db: Session, user: User, user_agent: str) -> tuple[str, UserSession]:
    raw = new_token()
    sess = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw),
        csrf_token=new_token(24),
        expires_at=_now() + timedelta(hours=get_settings().session_ttl_hours),
        user_agent=user_agent[:300],
    )
    db.add(sess)
    record_audit(db, "auth.login", actor_id=user.id, entity_type="user", entity_id=user.id)
    db.commit()
    return raw, sess


def resolve_session(db: Session, raw_token: str) -> tuple[User, UserSession] | None:
    sess = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(raw_token)))
    if not sess or sess.revoked_at or _aware(sess.expires_at) < _now():
        return None
    user = db.get(User, sess.user_id)
    if not user or user.status != "active":
        return None
    return user, sess


def revoke_session(db: Session, sess: UserSession) -> None:
    sess.revoked_at = _now()
    db.commit()


def revoke_all_sessions(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=_now())
    )
    record_audit(db, "auth.logout_all", actor_id=user_id, entity_type="user", entity_id=user_id)
    db.commit()


def request_password_reset(db: Session, email: str, client_key: str) -> None:
    email = normalize_email(email)
    if not rate_limiter.hit(f"reset:{email}", 3) or not rate_limiter.hit(f"reset-ip:{client_key}", 10):
        raise RateLimited("Too many reset requests. Please wait a minute and try again.")
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        return  # do not reveal whether an account exists
    raw = _issue_token(db, user, "reset_password", RESET_TTL)
    link = f"{get_settings().public_base_url}/reset-password?token={raw}"
    send_email(
        user.email,
        "Reset your Roleprint password",
        f"Use this link to choose a new password:\n\n{link}\n\nIt expires in 30 minutes. "
        "If you did not request this, you can ignore this email.",
        dev_link=link,
    )
    db.commit()


def _consume_token(db: Session, raw: str, purpose: str) -> User:
    tok = db.scalar(
        select(AuthToken).where(AuthToken.token_hash == hash_token(raw), AuthToken.purpose == purpose)
    )
    if not tok or tok.used_at or _aware(tok.expires_at) < _now():
        raise AppError("This link is invalid or has expired.", code="invalid_token")
    tok.used_at = _now()
    user = db.get(User, tok.user_id)
    if not user:
        raise AppError("This link is invalid or has expired.", code="invalid_token")
    return user


def reset_password(db: Session, raw: str, password: str) -> None:
    user = _consume_token(db, raw, "reset_password")
    user.password_hash = hash_password(password)
    # A password reset revokes every existing session.
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=_now())
    )
    record_audit(db, "auth.password_reset", actor_id=user.id, entity_type="user", entity_id=user.id)
    db.commit()


def verify_email(db: Session, raw: str) -> None:
    user = _consume_token(db, raw, "verify_email")
    user.email_verified_at = user.email_verified_at or _now()
    db.commit()


def resend_verification(db: Session, user: User) -> None:
    if user.email_verified_at:
        return
    if not rate_limiter.hit(f"verify:{user.id}", 3):
        raise RateLimited("Please wait a minute before requesting another email.")
    _issue_verification(db, user)
    db.commit()


def delete_account(db: Session, user: User, password: str) -> None:
    if not verify_password(password, user.password_hash):
        raise Unauthorized("Password is incorrect.", code="invalid_credentials")
    from app.modules.documents.service import delete_user_files  # local import avoids cycle

    delete_user_files(user.id)
    record_audit(db, "account.deleted", actor_id=None, entity_type="user", entity_id=user.id)
    db.delete(user)  # cascades to every user-owned row
    db.commit()
