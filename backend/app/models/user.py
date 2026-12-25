from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin


def default_preferences() -> dict[str, Any]:
    return {"default_mode": "general", "allergens": [], "diet": "none"}


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120), default="")
    is_active: Mapped[bool] = mapped_column(default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(default=None)

    # Personalisation: default analysis mode, allergens to alert on, diet preference.
    preferences: Mapped[dict[str, Any]] = mapped_column(default=default_preferences)

    # Subscription state. "free" needs no billing provider at all.
    plan: Mapped[str] = mapped_column(String(20), default="free")
    plan_status: Mapped[str] = mapped_column(String(20), default="active")
    stripe_customer_id: Mapped[str | None] = mapped_column(String(64), default=None, index=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(64), default=None)
    plan_renews_at: Mapped[datetime | None] = mapped_column(default=None)
