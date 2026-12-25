"""Plan catalogue and monthly usage metering."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import QuotaExceededError
from app.models import UsageEvent, User
from app.schemas import PlanOut, UsageOut


@dataclass(frozen=True)
class Plan:
    id: str
    name: str
    price_monthly: float
    monthly_scans: int
    features: tuple[str, ...]


def plans() -> dict[str, Plan]:
    s = get_settings()
    return {
        "free": Plan(
            "free",
            "Free",
            0,
            s.free_monthly_scans,
            (
                f"{s.free_monthly_scans} scans per month",
                "Photo OCR and text analysis",
                "General, diabetes and weight-loss scores",
                "Allergen and diet alerts",
                "AI explanations",
                "Scan history",
            ),
        ),
        "pro": Plan(
            "pro",
            "Pro",
            4.99,
            s.pro_monthly_scans,
            (
                f"{s.pro_monthly_scans} scans per month",
                "Everything in Free",
                "CSV export of your history",
                "Support the project",
            ),
        ),
    }


def plan_out() -> list[PlanOut]:
    return [
        PlanOut(
            id=p.id,
            name=p.name,
            price_monthly=p.price_monthly,
            currency="USD",
            monthly_scans=p.monthly_scans,
            features=list(p.features),
        )
        for p in plans().values()
    ]


def effective_plan(user: User) -> Plan:
    catalogue = plans()
    if user.plan == "pro" and user.plan_status in ("active", "trialing", "past_due"):
        return catalogue["pro"]
    return catalogue["free"]


def current_period(now: datetime | None = None) -> tuple[datetime, datetime]:
    now = now or datetime.now(UTC)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)
    return start, end


async def usage_for(db: AsyncSession, user: User) -> UsageOut:
    plan = effective_plan(user)
    start, end = current_period()
    used = await db.scalar(
        select(func.count())
        .select_from(UsageEvent)
        .where(UsageEvent.user_id == user.id, UsageEvent.kind == "scan", UsageEvent.created_at >= start)
    )
    return UsageOut(
        plan=plan.id,
        plan_name=plan.name,
        scans_used=int(used or 0),
        scans_limit=plan.monthly_scans,
        period_start=start,
        period_end=end,
    )


async def ensure_scan_quota(db: AsyncSession, user: User) -> None:
    usage = await usage_for(db, user)
    if usage.scans_used >= usage.scans_limit:
        raise QuotaExceededError(
            f"You've used all {usage.scans_limit} scans in your {usage.plan_name} plan this month. "
            "Upgrade to Pro or wait until your quota resets.",
            details={
                "scans_used": usage.scans_used,
                "scans_limit": usage.scans_limit,
                "resets_at": usage.period_end.isoformat(),
            },
        )


def record_scan(db: AsyncSession, user_id: uuid.UUID) -> None:
    db.add(UsageEvent(user_id=user_id, kind="scan"))
