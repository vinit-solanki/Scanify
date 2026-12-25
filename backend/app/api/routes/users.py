from __future__ import annotations

from fastapi import APIRouter, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, CurrentUser
from app.core.errors import UnprocessableError
from app.core.security import verify_password
from app.models import User
from app.schemas import ChangePasswordIn, DeleteAccountIn, UsageOut, UserOut, UserUpdateIn
from app.services import auth as auth_service
from app.services import plans

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
async def me(user: User = CurrentUser) -> User:
    return user


@router.patch("/me", response_model=UserOut)
async def update_me(body: UserUpdateIn, user: User = CurrentUser, db: AsyncSession = DB) -> User:
    if body.full_name is not None:
        user.full_name = body.full_name.strip()
    if body.preferences is not None:
        user.preferences = body.preferences.model_dump()
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/me/usage", response_model=UsageOut)
async def my_usage(user: User = CurrentUser, db: AsyncSession = DB) -> UsageOut:
    return await plans.usage_for(db, user)


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(body: ChangePasswordIn, user: User = CurrentUser, db: AsyncSession = DB) -> Response:
    await auth_service.change_password(db, user, body.current_password, body.new_password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(body: DeleteAccountIn, user: User = CurrentUser, db: AsyncSession = DB) -> Response:
    """Permanently delete the account and every scan (GDPR-style erasure)."""
    if not verify_password(body.password, user.password_hash):
        raise UnprocessableError("Your password is incorrect.", code="invalid_password")
    await db.delete(user)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
