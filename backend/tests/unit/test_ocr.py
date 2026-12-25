import io

import pytest
from PIL import Image

from app.analysis.pipeline import analyze_label
from app.core.errors import PayloadTooLargeError, UnprocessableError
from app.integrations import ocr
from tests.conftest import FIXTURES, requires_tesseract


def test_rejects_non_images() -> None:
    with pytest.raises(UnprocessableError):
        ocr.load_image(b"definitely not an image")


def test_rejects_empty_upload() -> None:
    with pytest.raises(UnprocessableError):
        ocr.load_image(b"")


def test_rejects_oversized_upload() -> None:
    with pytest.raises(PayloadTooLargeError):
        ocr.load_image(b"0" * (ocr.get_settings().max_upload_bytes + 1))


def test_preprocess_upscales_small_images() -> None:
    img = Image.new("RGB", (400, 300), "white")
    out = ocr.preprocess(img)
    assert out.mode == "L" and max(out.size) >= 1600


def test_accepts_png() -> None:
    buf = io.BytesIO()
    Image.new("RGB", (10, 10), "white").save(buf, format="PNG")
    assert ocr.load_image(buf.getvalue()).size == (10, 10)


@requires_tesseract
async def test_us_two_column_label_is_read_correctly() -> None:
    result = await ocr.extract_text((FIXTURES / "oreo_label.jpg").read_bytes())
    report = analyze_label(result.text, source="image")
    s = report.nutrition.per_serving
    assert report.nutrition.serving_size_g == 34
    assert s is not None
    assert (s.energy_kcal, s.fat_g, s.saturated_fat_g, s.carbohydrate_g, s.sugars_g) == (160, 7, 2, 25, 14)
    assert s.sodium_mg == 135
    assert {a.code for a in report.allergens.contains} >= {"gluten", "soy"}
    assert report.ingredients.items[0].name.lower().startswith("unbleached enriched flour")
    assert report.scores["general"].category == "Poor"


@requires_tesseract
async def test_ocr_g_misreads_are_repaired_on_a_real_photo() -> None:
    result = await ocr.extract_text((FIXTURES / "doritos_label.jpg").read_bytes())
    report = analyze_label(result.text, source="image")
    s = report.nutrition.per_serving
    assert s is not None
    assert (s.energy_kcal, s.fat_g, s.carbohydrate_g, s.protein_g, s.sodium_mg) == (150, 8, 18, 2, 180)
    assert {"E621", "E129"} <= {a.code for a in report.additives}
    assert "milk" in {a.code for a in report.allergens.contains}


def test_preprocess_caps_large_images() -> None:
    out = ocr.preprocess(Image.new("RGB", (4000, 3000), "white"))
    assert max(out.size) == 2400


def _fake_tesseract(monkeypatch: pytest.MonkeyPatch, passes: list[tuple[str, float]]) -> list[float]:
    """Replace Tesseract: each call returns the next text, or raises like a timeout."""
    timeouts: list[float] = []
    results = iter(passes)

    def fake(_img, *, lang, config, timeout):  # type: ignore[no-untyped-def]
        timeouts.append(timeout)
        text, takes = next(results)
        if takes > timeout:
            raise RuntimeError("Tesseract process timeout")
        return text

    monkeypatch.setattr(ocr.pytesseract, "image_to_string", fake)
    return timeouts


def test_second_pass_timing_out_keeps_the_first_result(monkeypatch: pytest.MonkeyPatch) -> None:
    timeouts = _fake_tesseract(monkeypatch, [("Sugar 5g", 0), ("never", 999)])
    result = ocr._run_ocr(Image.new("RGB", (800, 600), "white"))
    assert result.text == "Sugar 5g" and result.passes == 2
    assert all(t <= ocr.get_settings().ocr_timeout_seconds for t in timeouts)  # one budget, not per pass


def test_first_pass_timing_out_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_tesseract(monkeypatch, [("never", 999)])
    with pytest.raises(RuntimeError):
        ocr._run_ocr(Image.new("RGB", (800, 600), "white"))
