from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin


class Scan(IdMixin, TimestampMixin, Base):
    """One analysed label. The full analysis report is stored as JSON; the handful of
    fields we filter/sort/aggregate on are denormalised into real columns."""

    __tablename__ = "scans"
    __table_args__ = (Index("ix_scans_user_created", "user_id", "created_at"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(160), default="")
    source: Mapped[str] = mapped_column(String(10))  # "image" | "text"
    mode: Mapped[str] = mapped_column(String(20))
    raw_text: Mapped[str] = mapped_column(Text)
    is_favorite: Mapped[bool] = mapped_column(default=False)

    score: Mapped[float]
    category: Mapped[str] = mapped_column(String(20))
    nutri_grade: Mapped[str | None] = mapped_column(String(1), default=None)
    processing_level: Mapped[int | None] = mapped_column(default=None)
    confidence: Mapped[float] = mapped_column(default=0.0)

    report: Mapped[dict[str, Any]]
    explanation: Mapped[dict[str, Any]]
    explanation_status: Mapped[str] = mapped_column(String(12), default="ready")
