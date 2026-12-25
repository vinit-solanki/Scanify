"""Optional Stripe billing.

Stripe has no monthly fee, so this stays free until you earn money. Without Stripe keys:
* in development, "upgrade" is simulated so the whole flow can be exercised locally;
* in production, billing endpoints report that payments aren't enabled yet.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError, ServiceUnavailableError
from app.models import User

logger = logging.getLogger(__name__)


def _stripe() -> Any:
    try:
        import stripe  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover
        raise ServiceUnavailableError("Billing isn't installed on this server.", code="billing_unavailable") from exc
    stripe.api_key = get_settings().stripe_secret_key
    return stripe


def billing_mode() -> str:
    settings = get_settings()
    if settings.stripe_enabled:
        return "stripe"
    return "simulated" if not settings.is_production else "disabled"


async def start_checkout(db: AsyncSession, user: User) -> str:
    settings = get_settings()
    mode = billing_mode()
    success = f"{settings.frontend_url.rstrip('/')}/app/billing?status=success"
    if mode == "disabled":
        raise ServiceUnavailableError("Paid plans aren't available yet. Stay tuned!", code="billing_disabled")
    if mode == "simulated":
        user.plan, user.plan_status = "pro", "active"
        user.plan_renews_at = None
        await db.commit()
        logger.info("Simulated upgrade to Pro", extra={"user_id": str(user.id)})
        return success + "&simulated=1"

    stripe = _stripe()
    if not user.stripe_customer_id:
        customer = stripe.Customer.create(
            email=user.email, name=user.full_name or None, metadata={"user_id": str(user.id)}
        )
        user.stripe_customer_id = customer["id"]
        await db.commit()
    session = stripe.checkout.Session.create(
        mode="subscription",
        customer=user.stripe_customer_id,
        line_items=[{"price": settings.stripe_price_pro_monthly, "quantity": 1}],
        success_url=success,
        cancel_url=f"{settings.frontend_url.rstrip('/')}/app/billing?status=cancelled",
        client_reference_id=str(user.id),
        allow_promotion_codes=True,
    )
    return session["url"]


async def open_portal(db: AsyncSession, user: User) -> str:
    settings = get_settings()
    mode = billing_mode()
    back = f"{settings.frontend_url.rstrip('/')}/app/billing"
    if mode == "simulated":
        user.plan, user.plan_status, user.plan_renews_at = "free", "active", None
        await db.commit()
        return back + "?status=downgraded&simulated=1"
    if mode == "disabled" or not user.stripe_customer_id:
        raise AppError("There's no subscription to manage yet.", code="no_subscription")
    session = _stripe().billing_portal.Session.create(customer=user.stripe_customer_id, return_url=back)
    return session["url"]


def _status_to_plan(status: str) -> tuple[str, str]:
    if status in ("active", "trialing", "past_due"):
        return "pro", status
    return "free", status


async def handle_webhook(db: AsyncSession, payload: bytes, signature: str | None) -> None:
    settings = get_settings()
    if not settings.stripe_enabled or not settings.stripe_webhook_secret:
        raise ServiceUnavailableError("Billing isn't configured.", code="billing_unavailable")
    stripe = _stripe()
    try:
        event = stripe.Webhook.construct_event(payload, signature or "", settings.stripe_webhook_secret)
    except Exception as exc:  # stripe.error.SignatureVerificationError, ValueError
        raise AppError("Invalid webhook signature.", code="invalid_signature") from exc

    kind = event["type"]
    obj = event["data"]["object"]
    if kind == "checkout.session.completed":
        user_id = _uuid(obj.get("client_reference_id"))
        user = await db.get(User, user_id) if user_id else None
        if user:
            user.stripe_customer_id = obj.get("customer") or user.stripe_customer_id
            user.stripe_subscription_id = obj.get("subscription")
            user.plan, user.plan_status = "pro", "active"
    elif kind in ("customer.subscription.created", "customer.subscription.updated", "customer.subscription.deleted"):
        user = await db.scalar(select(User).where(User.stripe_customer_id == obj.get("customer")))
        if user:
            status = "canceled" if kind.endswith("deleted") else obj.get("status", "canceled")
            user.plan, user.plan_status = _status_to_plan(status)
            user.stripe_subscription_id = obj.get("id")
            period_end = obj.get("current_period_end")
            user.plan_renews_at = datetime.fromtimestamp(period_end, UTC) if period_end else None
    await db.commit()
    logger.info("Stripe webhook processed", extra={"event_type": kind})


def _uuid(value: Any) -> Any:
    import uuid

    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None
