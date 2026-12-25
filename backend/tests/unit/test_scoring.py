import pytest

from app.analysis.models import Nutrients
from app.analysis.nutriscore import compute_nutri_score
from app.analysis.pipeline import NoLabelDataError, analyze_label, normalize_mode
from app.analysis.scoring import _soft_floor, category_for, interpolate
from tests.conftest import BISCUIT_LABEL, OATS_LABEL


def test_interpolate_clamps_and_interpolates() -> None:
    curve = [(0, 4), (10, 0), (20, -10)]
    assert interpolate(-5, curve) == 4
    assert interpolate(5, curve) == 2
    assert interpolate(15, curve) == -5
    assert interpolate(99, curve) == -10


def test_soft_floor_keeps_low_scores_distinct_and_positive() -> None:
    assert _soft_floor(50) == 50
    assert 0 < _soft_floor(-20) < _soft_floor(0) < _soft_floor(10) < 20


@pytest.mark.parametrize(("value", "category"), [(95, "Excellent"), (60, "Good"), (45, "Fair"), (10, "Poor")])
def test_categories(value: int, category: str) -> None:
    assert category_for(value) == category


def test_oats_score_well_in_every_mode() -> None:
    report = analyze_label(OATS_LABEL)
    assert report.scores["general"].value >= 85
    assert report.scores["general"].category == "Excellent"
    assert all(s.value >= 60 for s in report.scores.values())
    assert report.nutri_score is not None and report.nutri_score.grade == "A"
    assert report.processing.level == 1


def test_sugary_biscuit_scores_poorly_and_explains_why() -> None:
    report = analyze_label(BISCUIT_LABEL, mode="diabetes")
    assert report.mode == "diabetes"
    assert report.score.value == report.scores["diabetes"].value
    assert report.scores["general"].value < 30
    assert report.scores["diabetes"].value < report.scores["general"].value
    codes = {f.code for f in report.scores["general"].factors}
    assert {"saturated_fat", "sugars", "ultra_processed"} <= codes
    assert report.nutri_score is not None and report.nutri_score.grade == "E"
    for score in report.scores.values():
        assert 0 <= score.value <= 100


def test_ingredients_only_is_capped_and_flagged() -> None:
    report = analyze_label("Ingredients: rolled oats, almonds, raisins.")
    assert report.scores["general"].value <= 79
    assert report.confidence.value < 0.7


def test_no_label_data() -> None:
    with pytest.raises(NoLabelDataError):
        analyze_label("Best before end: see lid. Keep refrigerated.")


def test_mode_aliases() -> None:
    assert normalize_mode("Weight Loss") == "weight_loss"
    assert normalize_mode("diabetic") == "diabetes"
    assert normalize_mode("nonsense") == "general"


def test_nutri_score_beverage_is_never_a() -> None:
    water_like = Nutrients(energy_kcal=1, sugars_g=0, saturated_fat_g=0, sodium_mg=1, fiber_g=0, protein_g=0)
    result = compute_nutri_score(water_like, beverage=True, fruit_veg_pct=0)
    assert result is not None and result.grade != "A"


def test_nutri_score_needs_enough_data() -> None:
    assert compute_nutri_score(Nutrients(energy_kcal=100), beverage=False, fruit_veg_pct=0) is None
