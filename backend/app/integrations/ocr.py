"""Tesseract OCR with label-oriented preprocessing.

Tesseract is CPU-bound and blocking, so it runs in a worker thread behind a concurrency
limiter: the event loop stays responsive and a burst of uploads can't exhaust the 512 MB
of a free-tier instance.
"""

from __future__ import annotations

import io
import logging
import os
import re
import shutil
import time
from dataclasses import dataclass

import anyio
from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.core.errors import PayloadTooLargeError, ServiceUnavailableError, UnprocessableError

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

Image.MAX_IMAGE_PIXELS = 40_000_000  # decompression-bomb guard
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "BMP", "TIFF", "GIF", "MPO"}
_WINDOWS_DEFAULT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
_LABEL_WORDS = re.compile(
    r"ingredient|nutrition|energy|calorie|protein|carbohydrate|sugar|fat|sodium|salt|fib(?:er|re)|serving|kcal",
    re.IGNORECASE,
)

_limiter: anyio.CapacityLimiter | None = None
_available: bool | None = None


@dataclass
class OcrResult:
    text: str
    passes: int
    width: int
    height: int


def _configure() -> bool:
    global _available
    if _available is not None:
        return _available
    if pytesseract is None:
        _available = False
        return False
    cmd = get_settings().tesseract_cmd
    if not cmd and os.name == "nt" and os.path.exists(_WINDOWS_DEFAULT):
        cmd = _WINDOWS_DEFAULT
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    try:
        version = pytesseract.get_tesseract_version()
        logger.info("Tesseract %s ready", version)
        _available = True
    except Exception:  # noqa: BLE001
        logger.warning(
            "Tesseract not found (cmd=%s, on PATH=%s); image scans are disabled", cmd, shutil.which("tesseract")
        )
        _available = False
    return _available


def ocr_available() -> bool:
    return _configure()


def _get_limiter() -> anyio.CapacityLimiter:
    global _limiter
    if _limiter is None:
        _limiter = anyio.CapacityLimiter(max(1, get_settings().ocr_max_concurrency))
    return _limiter


def load_image(data: bytes) -> Image.Image:
    settings = get_settings()
    if len(data) > settings.max_upload_bytes:
        raise PayloadTooLargeError(f"Images must be smaller than {settings.max_upload_mb} MB.")
    if not data:
        raise UnprocessableError("The uploaded file is empty.", code="invalid_image")
    try:
        probe = Image.open(io.BytesIO(data))
        fmt = probe.format
        probe.verify()
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise UnprocessableError(
            "That file isn't a readable image. Please upload a JPG, PNG or WEBP.", code="invalid_image"
        ) from exc
    if fmt not in ALLOWED_FORMATS:
        raise UnprocessableError(
            f"Unsupported image format ({fmt}). Please upload a JPG, PNG or WEBP.", code="invalid_image"
        )
    return image


def preprocess(image: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(image)  # phone photos are often stored rotated
    if image.mode in ("RGBA", "LA", "P"):
        background = Image.new("RGB", image.size, "white")
        rgba = image.convert("RGBA")
        background.paste(rgba, mask=rgba.split()[-1])
        image = background
    gray = image.convert("L")
    longest = max(gray.size)
    if longest < 1600:
        scale = 2000 / longest
        gray = gray.resize((int(gray.width * scale), int(gray.height * scale)), Image.Resampling.LANCZOS)
    elif longest > 2400:  # more pixels cost time without helping label-sized text
        scale = 2400 / longest
        gray = gray.resize((int(gray.width * scale), int(gray.height * scale)), Image.Resampling.LANCZOS)
    gray = ImageOps.autocontrast(gray, cutoff=1)
    return gray.filter(ImageFilter.SHARPEN)


def _binarize(gray: Image.Image) -> Image.Image:
    # Otsu threshold from the histogram, no numpy needed.
    hist = gray.histogram()
    total = sum(hist)
    sum_all = sum(i * h for i, h in enumerate(hist))
    sum_b = w_b = 0.0
    best, threshold = 0.0, 127
    for i, h in enumerate(hist):
        w_b += h
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += i * h
        m_b, m_f = sum_b / w_b, (sum_all - sum_b) / w_f
        between = w_b * w_f * (m_b - m_f) ** 2
        if between > best:
            best, threshold = between, i
    return gray.point(lambda p: 255 if p > threshold else 0)


def _label_score(text: str) -> int:
    return len(_LABEL_WORDS.findall(text)) * 10 + min(len(text), 2000) // 100


def _run_ocr(image: Image.Image) -> OcrResult:
    """Read a label within one time budget (``OCR_TIMEOUT_SECONDS``) for the whole request.

    Normally browsers read photos themselves and send text; this path serves API clients and
    browsers that can't run OCR, so it must stay bounded on a small free-tier CPU.
    """
    settings = get_settings()
    deadline = time.monotonic() + settings.ocr_timeout_seconds
    gray = preprocess(image)

    def read(img: Image.Image, psm: int) -> str:
        remaining = deadline - time.monotonic()
        if remaining < 1:
            raise RuntimeError("OCR time budget used up")
        return pytesseract.image_to_string(
            img, lang=settings.ocr_languages, config=f"--oem 1 --psm {psm}", timeout=remaining
        )

    # psm 3 (automatic page segmentation) keeps side-by-side blocks apart, which matters on
    # packs that print the nutrition panel next to the ingredient list. psm 4/6 merge them.
    text = read(gray, 3)
    passes = 1
    if _label_score(text) < 40 and deadline - time.monotonic() > 5:
        # Low-contrast or busy packaging: try a binarised image in single-block mode.
        passes = 2
        try:
            alt = read(_binarize(gray), 6)
        except RuntimeError:  # out of time: the first pass is still a usable answer
            alt = ""
        if _label_score(alt) > _label_score(text):
            text = alt
    return OcrResult(text=text.strip(), passes=passes, width=image.width, height=image.height)


async def extract_text(data: bytes) -> OcrResult:
    if not ocr_available():
        raise ServiceUnavailableError(
            "Image scanning is temporarily unavailable. You can paste the label text instead.", code="ocr_unavailable"
        )
    image = load_image(data)
    try:
        return await anyio.to_thread.run_sync(_run_ocr, image, limiter=_get_limiter())
    except RuntimeError as exc:  # pytesseract raises RuntimeError on timeout
        raise UnprocessableError(
            "Reading this photo on the server took too long. Try again, or paste the label text instead.",
            code="ocr_timeout",
        ) from exc
