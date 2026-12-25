from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AuthError
from app.core.rate_limit import client_ip, limiter
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User

_bearer = HTTPBearer(auto_error=False)

DB = Depends(get_db)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = DB,
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthError("Please sign in to continue.", code="not_authenticated")
    user_id = decode_access_token(credentials.credentials)
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthError("Please sign in to continue.", code="not_authenticated")
    return user


CurrentUser = Depends(get_current_user)


def rate_limit(
    name: str, limit: int | Callable[[], int], window_seconds: int, *, per_user: bool = False
) -> Callable[..., Awaitable[None]]:
    """Dependency factory: limit requests per client IP (or per user) for one endpoint."""

    async def dependency(request: Request) -> None:
        key = client_ip(request)
        if per_user:
            auth = request.headers.get("authorization", "")
            if auth.lower().startswith("bearer "):
                with contextlib.suppress(AuthError):  # the auth dependency rejects bad tokens
                    key = "u:" + str(decode_access_token(auth[7:]))
        value = limit() if callable(limit) else limit
        await limiter.hit(f"{name}:{key}", limit=value, window_seconds=window_seconds)

    return dependency
