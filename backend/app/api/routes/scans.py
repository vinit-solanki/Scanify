from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis.pipeline import normalize_mode
from app.api.deps import DB, CurrentUser, rate_limit
from app.core.config import get_settings
from app.core.errors import ForbiddenError, PayloadTooLargeError
from app.models import User
from app.schemas import Page, ScanOut, ScanSummary, ScanUpdateIn, StatsOut
from app.services import plans
from app.services import scans as scan_service

router = APIRouter(prefix="/scans", tags=["scans"])


async def read_upload(image: UploadFile | None) -> bytes | None:
    if image is None or not image.filename:
        return None
    limit = get_settings().max_upload_bytes
    data = await image.read(limit + 1)
    if len(data) > limit:
        raise PayloadTooLargeError(f"Images must be smaller than {get_settings().max_upload_mb} MB.")
    return data


def _schedule_ai(background: BackgroundTasks, scan_id: uuid.UUID, mode: str) -> None:
    if get_settings().llm_enabled:
        background.add_task(scan_service.generate_ai_explanation_task, scan_id, mode)


@router.post(
    "",
    response_model=ScanOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("scan", 20, 60, per_user=True))],
)
async def create_scan(
    background: BackgroundTasks,
    image: UploadFile | None = File(default=None, description="Photo of the label (JPG, PNG, WEBP)"),
    text: str | None = Form(default=None, description="Label text, if not uploading a photo"),
    mode: str | None = Form(default=None),
    title: str | None = Form(default=None, max_length=160),
    source: Literal["text", "image"] | None = Form(
        default=None, description='"image" when the text was read from a photo on the device'
    ),
    user: User = CurrentUser,
    db: AsyncSession = DB,
) -> ScanOut:
    chosen = normalize_mode(mode or (user.preferences or {}).get("default_mode"))
    scan = await scan_service.create_scan(
        db, user, text=text, image=await read_upload(image), mode=chosen, title=title, text_source=source
    )
    _schedule_ai(background, scan.id, scan.mode)
    return scan_service.to_out(scan)


@router.get("", response_model=Page[ScanSummary])
async def list_scans(
    q: str | None = Query(default=None, max_length=80),
    mode: Literal["general", "diabetes", "weight_loss"] | None = None,
    category: Literal["Excellent", "Good", "Fair", "Poor"] | None = None,
    favorite: bool | None = None,
    sort: Literal["newest", "oldest", "score_desc", "score_asc"] = "newest",
    page: int = Query(default=1, ge=1, le=10_000),
    page_size: int = Query(default=20, ge=1, le=50),
    user: User = CurrentUser,
    db: AsyncSession = DB,
) -> Page[ScanSummary]:
    return await scan_service.list_scans(
        db, user, q=q, mode=mode, category=category, favorite=favorite, sort=sort, page=page, page_size=page_size
    )


@router.get("/stats", response_model=StatsOut)
async def scan_stats(user: User = CurrentUser, db: AsyncSession = DB) -> StatsOut:
    return await scan_service.stats(db, user)


@router.get("/export.csv", response_class=Response)
async def export_scans(user: User = CurrentUser, db: AsyncSession = DB) -> Response:
    if plans.effective_plan(user).id != "pro":
        raise ForbiddenError("CSV export is a Pro feature.", code="pro_required")
    body = await scan_service.export_csv(db, user)
    return Response(
        body, media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="scanify-history.csv"'}
    )


@router.get("/{scan_id}", response_model=ScanOut)
async def get_scan(scan_id: uuid.UUID, user: User = CurrentUser, db: AsyncSession = DB) -> ScanOut:
    return scan_service.to_out(await scan_service.get_scan(db, user, scan_id))


@router.patch("/{scan_id}", response_model=ScanOut)
async def update_scan(
    scan_id: uuid.UUID, body: ScanUpdateIn, background: BackgroundTasks, user: User = CurrentUser, db: AsyncSession = DB
) -> ScanOut:
    scan = await scan_service.get_scan(db, user, scan_id)
    if await scan_service.update_scan(db, scan, title=body.title, is_favorite=body.is_favorite, mode=body.mode):
        _schedule_ai(background, scan.id, scan.mode)
    return scan_service.to_out(scan)


@router.post(
    "/{scan_id}/reanalyze",
    response_model=ScanOut,
    dependencies=[Depends(rate_limit("reanalyze", 20, 60, per_user=True))],
)
async def reanalyze_scan(
    scan_id: uuid.UUID, background: BackgroundTasks, user: User = CurrentUser, db: AsyncSession = DB
) -> ScanOut:
    scan = await scan_service.reanalyze_scan(db, user, await scan_service.get_scan(db, user, scan_id))
    _schedule_ai(background, scan.id, scan.mode)
    return scan_service.to_out(scan)


@router.delete("/{scan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scan(scan_id: uuid.UUID, user: User = CurrentUser, db: AsyncSession = DB) -> Response:
    await scan_service.delete_scan(db, await scan_service.get_scan(db, user, scan_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
