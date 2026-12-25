"""Accounts, sessions and password reset.

Sessions use a short-lived JWT access token (kept in memory by the SPA) plus a rotating,
opaque refresh token in an httpOnly cookie. Presenting an already-rotated refresh token
is treated as theft and revokes every session in that token's family.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AuthError, ConflictError, UnprocessableError
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    password_needs_rehash,
    verify_password,
)
from app.integrations.email import send_password_reset
from app.models import PasswordResetToken, RefreshToken, User
from app.models.user import default_preferences

logger = logging.getLogger(__name__)

# A rotated refresh token replayed within this window is treated as a multi-tab race.
REFRESH_REUSE_GRACE_SECONDS = 30


def _now() -> datetime:
    return datetime.now(UTC)


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(User.email == email.strip().lower()))


async def register(db: AsyncSession, *, email: str, password: str, full_name: str) -> User:
    email = email.strip().lower()
    if await get_user_by_email(db, email):
        raise ConflictError("An account with this email already exists.", code="email_taken")
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        preferences=default_preferences(),
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError("An account with this email already exists.", code="email_taken") from exc
    await db.refresh(user)
    logger.info("User registered", extra={"user_id": str(user.id)})
    return user


async def authenticate(db: AsyncSession, *, email: str, password: str) -> User:
    user = await get_user_by_email(db, email)
    if not verify_password(password, user.password_hash if user else None) or user is None:
        raise AuthError("Incorrect email or password.", code="invalid_credentials")
    if not user.is_active:
        raise AuthError("This account has been disabled.", code="account_disabled")
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.last_login_at = _now()
    await db.commit()
    return user


async def issue_session(
    db: AsyncSession, user: User, *, user_agent: str = "", family_id: uuid.UUID | None = None
) -> tuple[str, int, str]:
    """Return (access_token, expires_in_seconds, refresh_token)."""
    settings = get_settings()
    refresh = new_opaque_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh),
            family_id=family_id or uuid.uuid4(),
            expires_at=_now() + timedelta(days=settings.refresh_token_ttl_days),
            user_agent=user_agent[:255],
        )
    )
    await db.commit()
    access, expires_in = create_access_token(user.id)
    return access, expires_in, refresh


async def _has_live_successor(db: AsyncSession, family_id: uuid.UUID) -> bool:
    live = await db.scalar(
        select(RefreshToken.id).where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None)).limit(1)
    )
    return live is not None


async def rotate_session(db: AsyncSession, refresh_token: str, *, user_agent: str = "") -> tuple[User, str, int, str]:
    record = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token)))
    if record is None:
        raise AuthError("Your session has ended. Please sign in again.", code="session_invalid")
    if record.revoked_at is not None:
        if _now() - record.revoked_at <= timedelta(seconds=REFRESH_REUSE_GRACE_SECONDS) and await _has_live_successor(
            db, record.family_id
        ):
            # Two tabs refreshed at once: the other one already rotated this token and the
            # browser now holds its successor. Not theft; the client just retries.
            raise AuthError("Your session was refreshed in another tab.", code="session_rotated")
        # Reuse of a rotated token: someone may have stolen it. Kill the whole family.
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == record.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=_now())
        )
        await db.commit()
        logger.warning("Refresh token reuse detected", extra={"user_id": str(record.user_id)})
        raise AuthError("Your session has ended. Please sign in again.", code="session_invalid")
    if record.expires_at <= _now():
        raise AuthError("Your session has expired. Please sign in again.", code="session_expired")
    user = await db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise AuthError("Your session has ended. Please sign in again.", code="session_invalid")
    record.revoked_at = _now()
    access, expires_in, new_refresh = await issue_session(db, user, user_agent=user_agent, family_id=record.family_id)
    return user, access, expires_in, new_refresh


async def revoke_session(db: AsyncSession, refresh_token: str) -> None:
    record = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token)))
    if record and record.revoked_at is None:
        await db.execute(
            update(RefreshToken).where(RefreshToken.family_id == record.family_id).values(revoked_at=_now())
        )
        await db.commit()


async def revoke_all_sessions(db: AsyncSession, user_id: uuid.UUID) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


async def start_password_reset(db: AsyncSession, email: str) -> None:
    """Always succeeds from the caller's point of view, so emails can't be enumerated."""
    user = await get_user_by_email(db, email)
    if user is None or not user.is_active:
        return
    settings = get_settings()
    token = new_opaque_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=_now() + timedelta(minutes=settings.password_reset_ttl_minutes),
        )
    )
    await db.commit()
    link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"
    await send_password_reset(user.email, user.full_name, link)


async def complete_password_reset(db: AsyncSession, token: str, new_password: str) -> None:
    record = await db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token)))
    if record is None or record.used_at is not None or record.expires_at <= _now():
        raise UnprocessableError(
            "This reset link is invalid or has expired. Please request a new one.", code="reset_token_invalid"
        )
    user = await db.get(User, record.user_id)
    if user is None:
        raise UnprocessableError("This reset link is invalid or has expired.", code="reset_token_invalid")
    user.password_hash = hash_password(new_password)
    record.used_at = _now()
    await revoke_all_sessions(db, user.id)
    await db.commit()


async def change_password(db: AsyncSession, user: User, current: str, new: str) -> None:
    if not verify_password(current, user.password_hash):
        raise UnprocessableError("Your current password is incorrect.", code="invalid_password")
    user.password_hash = hash_password(new)
    await revoke_all_sessions(db, user.id)
    await db.commit()
