"""Authentication and CSRF dependencies."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import Forbidden, Unauthorized
from app.core.security import constant_time_equals
from app.modules.identity.models import User, UserSession
from app.modules.identity.service import resolve_session

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_HEADER = "x-csrf-token"


@dataclass
class AuthContext:
    user: User
    session: UserSession


def get_auth(request: Request, db: Session = Depends(get_db)) -> AuthContext:
    s = get_settings()
    raw = request.cookies.get(s.session_cookie_name)
    if not raw:
        raise Unauthorized("Please sign in to continue.")
    resolved = resolve_session(db, raw)
    if not resolved:
        raise Unauthorized("Your session has expired. Please sign in again.", code="session_expired")
    user, sess = resolved
    if request.method not in SAFE_METHODS:
        header = request.headers.get(CSRF_HEADER, "")
        if not header or not constant_time_equals(header, sess.csrf_token):
            raise Forbidden("Security check failed. Refresh the page and try again.", code="csrf_failed")
    return AuthContext(user=user, session=sess)


def current_user(ctx: AuthContext = Depends(get_auth)) -> User:
    return ctx.user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise Forbidden("Administrator access required.")
    return user


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"
