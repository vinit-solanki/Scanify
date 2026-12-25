"""Scan lifecycle: OCR -> analysis -> persist -> (background) AI explanation."""

from __future__ import annotations

import csv
import io
import logging
import uuid
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis.insights import build_rule_explanation
from app.analysis.models import AnalysisProfile, AnalysisReport, Explanation, Mode
from app.analysis.pipeline import NoLabelDataError, analyze_label
from app.core.config import get_settings
from app.core.errors import NotFoundError, PayloadTooLargeError, UnprocessableError
from app.db.session import get_sessionmaker
from app.integrations import llm, ocr
from app.models import Scan, User
from app.schemas import Page, ScanOut, ScanSummary, StatsOut
from app.services import plans

logger = logging.getLogger(__name__)

SORTS = {
    "newest": Scan.created_at.desc(),
    "oldest": Scan.created_at.asc(),
    "score_desc": Scan.score.desc(),
    "score_asc": Scan.score.asc(),
}


def profile_for(user: User | None) -> AnalysisProfile:
    if user is None:
        return AnalysisProfile()
    prefs = user.preferences or {}
    return AnalysisProfile(allergens=prefs.get("allergens") or [], diet=prefs.get("diet") or "none")


_NO_TEXT_IN_PHOTO = (
    "We couldn't read any text in that photo. Make sure the label is in focus, well lit and fills the frame."
)


async def read_label_text(*, text: str | None, image: bytes | None, text_source: str | None = None) -> tuple[str, str]:
    """Return (label_text, source) from pasted text, text read from a photo, or a photo.

    ``text_source="image"`` means the browser already ran OCR on a photo and sent only its
    text (the normal path: fast, and the photo stays on the device). The server reads the
    photo itself only when the browser couldn't.
    """
    settings = get_settings()
    if image:
        result = await ocr.extract_text(image)
        if len(result.text) < 15:
            raise UnprocessableError(_NO_TEXT_IN_PHOTO, code="no_text_found")
        return result.text, "image"
    from_photo = text_source == "image"
    text = (text or "").strip()
    if from_photo and len(text) < 15:
        raise UnprocessableError(_NO_TEXT_IN_PHOTO, code="no_text_found")
    if not text:
        raise UnprocessableError("Add a photo of the label or paste its text.", code="empty_input")
    if len(text) > settings.max_text_chars:
        raise PayloadTooLargeError(f"Label text must be under {settings.max_text_chars} characters.")
    return text, "image" if from_photo else "text"


def run_analysis(text: str, *, mode: Mode, profile: AnalysisProfile, source: str) -> AnalysisReport:
    try:
        return analyze_label(text, mode=mode, profile=profile, source=source)
    except NoLabelDataError as exc:
        raise UnprocessableError(str(exc), code="no_label_data") from exc


def initial_explanation(report: AnalysisReport, mode: Mode) -> Explanation:
    explanation = build_rule_explanation(report, mode)
    if get_settings().llm_enabled:
        explanation.status = "pending"
    return explanation


def auto_title(report: AnalysisReport) -> str:
    names = [i.name for i in report.ingredients.items[:2]]
    if names:
        return (" & ".join(names))[:80]
    kcal = report.nutrition.per_100g.energy_kcal
    return f"Label with {kcal:.0f} kcal/100g" if kcal else "Untitled scan"


def _apply_report(scan: Scan, report: AnalysisReport, explanation: Explanation) -> None:
    result = report.score
    scan.mode = report.mode
    scan.score = float(result.value)
    scan.category = result.category
    scan.nutri_grade = report.nutri_score.grade if report.nutri_score else None
    scan.processing_level = report.processing.level
    scan.confidence = report.confidence.value
    scan.report = report.model_dump(mode="json")
    scan.explanation = explanation.model_dump(mode="json")
    scan.explanation_status = explanation.status


async def create_scan(
    db: AsyncSession,
    user: User,
    *,
    text: str | None,
    image: bytes | None,
    mode: Mode,
    title: str | None,
    text_source: str | None = None,
) -> Scan:
    await plans.ensure_scan_quota(db, user)
    label_text, source = await read_label_text(text=text, image=image, text_source=text_source)
    report = run_analysis(label_text, mode=mode, profile=profile_for(user), source=source)
    explanation = initial_explanation(report, mode)
    scan = Scan(
        user_id=user.id, title=(title or "").strip()[:160] or auto_title(report), source=source, raw_text=label_text
    )
    _apply_report(scan, report, explanation)
    db.add(scan)
    plans.record_scan(db, user.id)  # only successful analyses count against the quota
    await db.commit()
    await db.refresh(scan)
    logger.info("Scan created", extra={"scan_id": str(scan.id), "source": source, "score": scan.score})
    return scan


async def get_scan(db: AsyncSession, user: User, scan_id: uuid.UUID) -> Scan:
    scan = await db.get(Scan, scan_id)
    if scan is None or scan.user_id != user.id:  # never reveal other users' scans exist
        raise NotFoundError("Scan not found.")
    return scan


async def update_scan(
    db: AsyncSession, scan: Scan, *, title: str | None, is_favorite: bool | None, mode: Mode | None
) -> bool:
    """Apply edits. Returns True when the mode changed (caller should refresh the AI explanation)."""
    if title is not None:
        scan.title = title.strip()[:160] or scan.title
    if is_favorite is not None:
        scan.is_favorite = is_favorite
    mode_changed = mode is not None and mode != scan.mode
    if mode_changed:
        report = AnalysisReport.model_validate(scan.report)
        report.mode = mode  # type: ignore[assignment]
        _apply_report(scan, report, initial_explanation(report, mode))  # type: ignore[arg-type]
    await db.commit()
    await db.refresh(scan)
    return mode_changed


async def reanalyze_scan(db: AsyncSession, user: User, scan: Scan) -> Scan:
    """Re-run the latest engine and the user's current profile on the stored label text."""
    report = run_analysis(scan.raw_text, mode=scan.mode, profile=profile_for(user), source=scan.source)  # type: ignore[arg-type]
    _apply_report(scan, report, initial_explanation(report, scan.mode))  # type: ignore[arg-type]
    await db.commit()
    await db.refresh(scan)
    return scan


async def delete_scan(db: AsyncSession, scan: Scan) -> None:
    await db.delete(scan)
    await db.commit()


def _filtered(user: User, q: str | None, mode: str | None, category: str | None, favorite: bool | None) -> Select:
    stmt = select(Scan).where(Scan.user_id == user.id)
    if q:
        like = f"%{q.strip()[:80]}%"
        stmt = stmt.where(or_(Scan.title.ilike(like), Scan.raw_text.ilike(like)))
    if mode:
        stmt = stmt.where(Scan.mode == mode)
    if category:
        stmt = stmt.where(Scan.category == category)
    if favorite is not None:
        stmt = stmt.where(Scan.is_favorite.is_(favorite))
    return stmt


async def list_scans(
    db: AsyncSession,
    user: User,
    *,
    q: str | None,
    mode: str | None,
    category: str | None,
    favorite: bool | None,
    sort: str,
    page: int,
    page_size: int,
) -> Page[ScanSummary]:
    stmt = _filtered(user, q, mode, category, favorite)
    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (
        await db.scalars(
            stmt.order_by(SORTS.get(sort, SORTS["newest"]), Scan.id).offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    return Page(items=[to_summary(s) for s in rows], total=total, page=page, page_size=page_size)


def _top_concern(report: dict[str, Any], mode: str) -> str | None:
    factors = (report.get("scores", {}).get(mode) or {}).get("factors") or []
    negative = [f for f in factors if f.get("impact", 0) < 0]
    return negative[0]["label"] if negative else None


def to_summary(scan: Scan) -> ScanSummary:
    report = scan.report or {}
    alerts = len((report.get("allergens") or {}).get("alerts") or []) + (
        1 if (report.get("diet") or {}).get("alert") else 0
    )
    return ScanSummary(
        id=scan.id,
        title=scan.title,
        source=scan.source,
        mode=scan.mode,
        score=int(round(scan.score)),  # type: ignore[arg-type]
        category=scan.category,
        nutri_grade=scan.nutri_grade,
        processing_level=scan.processing_level,
        confidence=scan.confidence,
        is_favorite=scan.is_favorite,
        created_at=scan.created_at,
        top_concern=_top_concern(report, scan.mode),
        alerts=alerts,
    )


def to_out(scan: Scan) -> ScanOut:
    summary = to_summary(scan)
    return ScanOut(
        **summary.model_dump(),
        raw_text=scan.raw_text,
        report=AnalysisReport.model_validate(scan.report),
        explanation=Explanation.model_validate(scan.explanation),
        updated_at=scan.updated_at,
    )


async def stats(db: AsyncSession, user: User) -> StatsOut:
    base = select(Scan).where(Scan.user_id == user.id)
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    start, _ = plans.current_period()
    this_month = (
        await db.scalar(select(func.count()).select_from(Scan).where(Scan.user_id == user.id, Scan.created_at >= start))
        or 0
    )
    avg = await db.scalar(select(func.avg(Scan.score)).where(Scan.user_id == user.id))
    favorites = (
        await db.scalar(
            select(func.count()).select_from(Scan).where(Scan.user_id == user.id, Scan.is_favorite.is_(True))
        )
        or 0
    )

    async def grouped(column: Any) -> dict[str, int]:
        rows = await db.execute(select(column, func.count()).where(Scan.user_id == user.id).group_by(column))
        return {str(k): int(v) for k, v in rows.all() if k is not None}

    recent = (await db.scalars(base.order_by(Scan.created_at.desc()).limit(60))).all()
    concerns: Counter[str] = Counter()
    for s in recent:
        for f in (s.report.get("scores", {}).get(s.mode) or {}).get("factors") or []:
            if f.get("impact", 0) <= -5:
                concerns[f["label"]] += 1
    return StatsOut(
        total_scans=total,
        scans_this_month=this_month,
        average_score=round(float(avg), 1) if avg is not None else None,
        favorites=favorites,
        categories=await grouped(Scan.category),
        nutri_grades=await grouped(Scan.nutri_grade),
        modes=await grouped(Scan.mode),
        top_concerns=[{"label": k, "count": v} for k, v in concerns.most_common(5)],
        recent_scores=[
            {
                "id": str(s.id),
                "title": s.title,
                "score": int(round(s.score)),
                "category": s.category,
                "created_at": s.created_at.isoformat(),
            }
            for s in reversed(recent[:30])
        ],
        usage=await plans.usage_for(db, user),
    )


async def export_csv(db: AsyncSession, user: User) -> str:
    rows = (await db.scalars(select(Scan).where(Scan.user_id == user.id).order_by(Scan.created_at.desc()))).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "date",
            "title",
            "mode",
            "score",
            "category",
            "nutri_score",
            "processing_level",
            "energy_kcal_100g",
            "sugars_g_100g",
            "saturated_fat_g_100g",
            "sodium_mg_100g",
            "protein_g_100g",
            "fiber_g_100g",
            "allergens",
        ]
    )
    for s in rows:
        n = (s.report.get("nutrition") or {}).get("per_100g") or {}
        allergens = ", ".join(a["label"] for a in (s.report.get("allergens") or {}).get("contains", []))
        writer.writerow(
            [
                s.created_at.date().isoformat(),
                s.title,
                s.mode,
                int(round(s.score)),
                s.category,
                s.nutri_grade or "",
                s.processing_level or "",
                n.get("energy_kcal"),
                n.get("sugars_g"),
                n.get("saturated_fat_g"),
                n.get("sodium_mg"),
                n.get("protein_g"),
                n.get("fiber_g"),
                allergens,
            ]
        )
    return buf.getvalue()


async def generate_ai_explanation_task(scan_id: uuid.UUID, mode: str) -> None:
    """Background task: enrich a scan with an AI explanation, falling back to rules."""
    async with get_sessionmaker()() as db:
        scan = await db.get(Scan, scan_id)
        if scan is None or scan.mode != mode:
            return
        report = AnalysisReport.model_validate(scan.report)
        ai = await llm.generate_ai_explanation(report, mode)  # type: ignore[arg-type]
        await db.refresh(scan)
        if scan.mode != mode:  # user switched mode while we were waiting; a newer task owns it
            return
        if ai is None:
            fallback = build_rule_explanation(report, mode)  # type: ignore[arg-type]
            scan.explanation = fallback.model_dump(mode="json")
            scan.explanation_status = "ready"
        else:
            scan.explanation = ai.model_dump(mode="json")
            scan.explanation_status = "ready"
        scan.updated_at = datetime.now(UTC)
        await db.commit()
