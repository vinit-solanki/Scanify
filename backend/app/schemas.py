"""Request and response models for the HTTP API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.analysis.knowledge.allergens import ALLERGEN_BY_CODE
from app.analysis.models import AnalysisReport, Diet, Explanation, Mode

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


# --- Auth -----------------------------------------------------------------------------------


def _check_password(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters.")
    if len(value) > 128:
        raise ValueError("Password must be at most 128 characters.")
    if value.isdigit() or value.isalpha():
        raise ValueError("Use a mix of letters and numbers or symbols.")
    return value


class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    full_name: str = Field(default="", max_length=120)

    _pw = field_validator("password")(_check_password)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str

    _pw = field_validator("password")(_check_password)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str

    _pw = field_validator("new_password")(_check_password)


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserOut


# --- Users ----------------------------------------------------------------------------------


class Preferences(BaseModel):
    default_mode: Mode = "general"
    allergens: list[str] = Field(default_factory=list)
    diet: Diet = "none"

    @field_validator("allergens")
    @classmethod
    def _known(cls, value: list[str]) -> list[str]:
        unknown = [v for v in value if v not in ALLERGEN_BY_CODE]
        if unknown:
            raise ValueError(f"Unknown allergen codes: {', '.join(unknown)}")
        return sorted(set(value))


class UsageOut(BaseModel):
    plan: str
    plan_name: str
    scans_used: int
    scans_limit: int
    period_start: datetime
    period_end: datetime


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    preferences: Preferences
    plan: str
    plan_status: str
    plan_renews_at: datetime | None
    created_at: datetime


class UserUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    preferences: Preferences | None = None


class DeleteAccountIn(BaseModel):
    password: str = Field(max_length=128)


# --- Scans ----------------------------------------------------------------------------------


class ScanSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source: str
    mode: Mode
    score: int
    category: str
    nutri_grade: str | None
    processing_level: int | None
    confidence: float
    is_favorite: bool
    created_at: datetime
    top_concern: str | None = None
    alerts: int = 0


class ScanOut(ScanSummary):
    raw_text: str
    report: AnalysisReport
    explanation: Explanation
    updated_at: datetime


class ScanUpdateIn(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    is_favorite: bool | None = None
    mode: Mode | None = None


class AnalyzeTextIn(BaseModel):
    text: str = Field(min_length=10, max_length=12_000)
    mode: Mode = "general"


class DemoResult(BaseModel):
    report: AnalysisReport
    explanation: Explanation
    raw_text: str


class StatsOut(BaseModel):
    total_scans: int
    scans_this_month: int
    average_score: float | None
    favorites: int
    categories: dict[str, int]
    nutri_grades: dict[str, int]
    modes: dict[str, int]
    top_concerns: list[dict[str, object]]
    recent_scores: list[dict[str, object]]
    usage: UsageOut


# --- Billing / meta -------------------------------------------------------------------------


class PlanOut(BaseModel):
    id: str
    name: str
    price_monthly: float
    currency: str
    monthly_scans: int
    features: list[str]


class CheckoutOut(BaseModel):
    url: str


class MetaOut(BaseModel):
    app_name: str
    version: str
    features: dict[str, bool]
    modes: list[dict[str, str]]
    allergens: list[dict[str, str]]
    diets: list[dict[str, str]]
    plans: list[PlanOut]
    limits: dict[str, int]


TokenOut.model_rebuild()
