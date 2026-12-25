"""Password hashing (Argon2id) and token primitives."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings
from app.core.errors import AuthError

_hasher = PasswordHasher()
_JWT_ALG = "HS256"
# Verifying against a real hash keeps login timing identical for unknown emails.
_DUMMY_HASH = _hasher.hash("timing-equaliser-not-a-real-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def create_access_token(user_id: uuid.UUID, *, extra: dict[str, Any] | None = None) -> tuple[str, int]:
    settings = get_settings()
    ttl = timedelta(minutes=settings.access_token_ttl_minutes)
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "type": "access", "iat": now, "exp": now + ttl, **(extra or {})}
    return jwt.encode(claims, settings.secret_key, algorithm=_JWT_ALG), int(ttl.total_seconds())


def decode_access_token(token: str) -> uuid.UUID:
    try:
        claims = jwt.decode(token, get_settings().secret_key, algorithms=[_JWT_ALG])
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("Your session has expired.", code="token_expired") from exc
    except jwt.PyJWTError as exc:
        raise AuthError("Invalid authentication token.", code="invalid_token") from exc
    if claims.get("type") != "access":
        raise AuthError("Invalid authentication token.", code="invalid_token")
    try:
        return uuid.UUID(claims["sub"])
    except (KeyError, ValueError) as exc:
        raise AuthError("Invalid authentication token.", code="invalid_token") from exc


def new_opaque_token() -> str:
    """A high-entropy random token for refresh / reset links. Only its hash is stored."""
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
