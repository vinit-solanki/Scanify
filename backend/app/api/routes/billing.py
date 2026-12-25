from __future__ import annotations

from fastapi import APIRouter, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, CurrentUser
from app.models import User
from app.schemas import CheckoutOut, UsageOut
from app.services import billing, plans

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/subscription")
async def subscription(user: User = CurrentUser, db: AsyncSession = DB) -> dict[str, object]:
    usage: UsageOut = await plans.usage_for(db, user)
    return {
        "plan": plans.effective_plan(user).id,
        "status": user.plan_status,
        "renews_at": user.plan_renews_at,
        "billing_mode": billing.billing_mode(),
        "usage": usage,
    }


@router.post("/checkout", response_model=CheckoutOut)
async def checkout(user: User = CurrentUser, db: AsyncSession = DB) -> CheckoutOut:
    return CheckoutOut(url=await billing.start_checkout(db, user))


@router.post("/portal", response_model=CheckoutOut)
async def portal(user: User = CurrentUser, db: AsyncSession = DB) -> CheckoutOut:
    return CheckoutOut(url=await billing.open_portal(db, user))


@router.post("/webhook", include_in_schema=False)
async def stripe_webhook(
    request: Request, db: AsyncSession = DB, stripe_signature: str | None = Header(default=None)
) -> dict[str, bool]:
    await billing.handle_webhook(db, await request.body(), stripe_signature)
    return {"received": True}
