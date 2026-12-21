"""Symmetric encryption for secrets stored in the database (AI provider API keys).

The key is derived from APP_ENCRYPTION_KEY, which is kept outside the database so a database dump alone
does not reveal stored secrets.
"""
from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def _fernet() -> Fernet:
    digest = hashlib.sha256(("roleprint:secrets:" + get_settings().app_encryption_key).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode() if value else ""


def decrypt_secret(token: str) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        # The encryption key changed; the secret must be re-entered.
        return ""


def mask_secret(value: str) -> str:
    return f"••••{value[-4:]}" if len(value) >= 8 else ("••••" if value else "")
