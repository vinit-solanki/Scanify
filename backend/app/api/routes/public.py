"""Unauthenticated endpoints: health, public config, and the try-before-signup demo."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.analysis.knowledge.allergens import ALLERGENS
from app.analysis.models import MODE_LABELS
from app.analysis.pipeline import normalize_mode
from app.api.deps import DB, rate_limit
from app.api.routes.scans import read_upload
from app.core.config import get_settings
from app.integrations import ocr
from app.schemas import DemoResult, MetaOut
from app.services import billing, plans
from app.services import scans as scan_service

router = APIRouter(tags=["public"])

_MODE_DESCRIPTIONS = {
    "general": "Balanced everyday nutrition",
    "diabetes": "Sugars, net carbs and blood-sugar impact",
    "weight_loss": "Calorie density, protein and satiety",
}
_DIETS = [
    {"id": "none", "label": "No preference"},
    {"id": "vegetarian", "label": "Vegetarian"},
    {"id": "eggless_vegetarian", "label": "Vegetarian (no egg)"},
    {"id": "vegan", "label": "Vegan"},
]


@router.get("/health")
async def health(db: AsyncSession = DB) -> dict[str, object]:
    db_ok = True
    try:
        await db.execute(sql_text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "version": __version__,
        "database": db_ok,
        "ocr": ocr.ocr_available(),
    }


@router.get("/meta", response_model=MetaOut)
async def meta() -> MetaOut:
    settings = get_settings()
    return MetaOut(
        app_name=settings.app_name,
        version=__version__,
        features={
            "ocr": ocr.ocr_available(),
            "ai_explanations": settings.llm_enabled,
            "billing": billing.billing_mode() != "disabled",
            "billing_simulated": billing.billing_mode() == "simulated",
            # In development the reset link is printed to the console instead.
            "password_reset_email": settings.email_enabled or not settings.is_production,
        },
        modes=[{"id": k, "label": v, "description": _MODE_DESCRIPTIONS[k]} for k, v in MODE_LABELS.items()],
        allergens=[{"id": a.code, "label": a.label} for a in ALLERGENS],
        diets=_DIETS,
        plans=plans.plan_out(),
        limits={
            "max_upload_mb": settings.max_upload_mb,
            "max_text_chars": settings.max_text_chars,
            "demo_scans_per_hour": settings.public_demo_scans_per_hour,
        },
    )


@router.post(
    "/demo/analyze",
    response_model=DemoResult,
    dependencies=[Depends(rate_limit("demo", lambda: get_settings().public_demo_scans_per_hour, 3600))],
)
async def demo_analyze(
    image: UploadFile | None = File(default=None),
    text: str | None = Form(default=None),
    mode: str | None = Form(default="general"),
    source: Literal["text", "image"] | None = Form(
        default=None, description='"image" when the text was read from a photo on the device'
    ),
) -> DemoResult:
    """Analyse a label without an account. Nothing is stored; AI narration is reserved for members."""
    label_text, label_source = await scan_service.read_label_text(
        text=text, image=await read_upload(image), text_source=source
    )
    chosen = normalize_mode(mode)
    report = scan_service.run_analysis(
        label_text, mode=chosen, profile=scan_service.profile_for(None), source=label_source
    )
    explanation = scan_service.build_rule_explanation(report, chosen)
    return DemoResult(report=report, explanation=explanation, raw_text=label_text)
