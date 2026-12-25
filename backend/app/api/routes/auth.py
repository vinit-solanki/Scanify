from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, rate_limit
from app.core.config import get_settings
from app.core.errors import AuthError
from app.models import User
from app.schemas import ForgotPasswordIn, LoginIn, RegisterIn, ResetPasswordIn, TokenOut, UserOut
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "scanify_refresh"


def _set_refresh_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=settings.refresh_token_ttl_days * 86400,
        httponly=True,
        secure=settings.is_production or settings.cookie_samesite == "none",
        samesite=settings.cookie_samesite,
        path=f"{settings.api_prefix}/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(REFRESH_COOKIE, path=f"{settings.api_prefix}/auth")


async def _session_response(db: AsyncSession, response: Response, request: Request, user: User) -> TokenOut:
    access, expires_in, refresh = await auth_service.issue_session(
        db, user, user_agent=request.headers.get("user-agent", "")
    )
    _set_refresh_cookie(response, refresh)
    return TokenOut(access_token=access, expires_in=expires_in, user=UserOut.model_validate(user))


@router.post(
    "/register",
    response_model=TokenOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("register", 10, 3600))],
)
async def register(body: RegisterIn, request: Request, response: Response, db: AsyncSession = DB) -> TokenOut:
    user = await auth_service.register(db, email=body.email, password=body.password, full_name=body.full_name)
    return await _session_response(db, response, request, user)


@router.post(
    "/login",
    response_model=TokenOut,
    dependencies=[Depends(rate_limit("login", lambda: get_settings().login_attempts_per_minute, 60))],
)
async def login(body: LoginIn, request: Request, response: Response, db: AsyncSession = DB) -> TokenOut:
    user = await auth_service.authenticate(db, email=body.email, password=body.password)
    return await _session_response(db, response, request, user)


@router.post("/refresh", response_model=TokenOut, dependencies=[Depends(rate_limit("refresh", 60, 60))])
async def refresh(
    request: Request, response: Response, db: AsyncSession = DB, scanify_refresh: str | None = Cookie(default=None)
) -> TokenOut:
    if not scanify_refresh:
        raise AuthError("Not signed in.", code="no_session")
    try:
        user, access, expires_in, new_refresh = await auth_service.rotate_session(
            db, scanify_refresh, user_agent=request.headers.get("user-agent", "")
        )
    except AuthError as exc:
        if exc.code != "session_rotated":  # in a race the browser already holds the new cookie
            _clear_refresh_cookie(response)
        raise
    _set_refresh_cookie(response, new_refresh)
    return TokenOut(access_token=access, expires_in=expires_in, user=UserOut.model_validate(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response, db: AsyncSession = DB, scanify_refresh: str | None = Cookie(default=None)
) -> Response:
    if scanify_refresh:
        await auth_service.revoke_session(db, scanify_refresh)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_refresh_cookie(response)
    return response


@router.post(
    "/password/forgot", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(rate_limit("forgot", 5, 3600))]
)
async def forgot_password(body: ForgotPasswordIn, db: AsyncSession = DB) -> dict[str, str]:
    await auth_service.start_password_reset(db, body.email)
    return {"message": "If an account exists for that email, a reset link is on its way."}


@router.post("/password/reset", dependencies=[Depends(rate_limit("reset", 10, 3600))])
async def reset_password(body: ResetPasswordIn, db: AsyncSession = DB) -> dict[str, str]:
    await auth_service.complete_password_reset(db, body.token, body.password)
    return {"message": "Your password has been updated. Please sign in."}
