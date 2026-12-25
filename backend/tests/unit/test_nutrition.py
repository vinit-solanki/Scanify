import pytest

from app.analysis.nutrition import parse_nutrition
from app.analysis.text import normalize_text
from tests.conftest import BISCUIT_LABEL


def parse(text: str):
    return parse_nutrition(normalize_text(text))


def test_multi_column_per_100g_and_serving() -> None:
    res = parse(BISCUIT_LABEL)
    f = res.facts
    assert f.basis == "per_100g"
    assert f.serving_size_g == 30
    assert f.per_100g.energy_kcal == 512
    assert f.per_100g.carbohydrate_g == 64
    assert f.per_100g.cholesterol_mg == 5  # mg stays mg (old engine turned this into 0.005)
    assert f.per_serving is not None and f.per_serving.energy_kcal == 154
    assert f.per_100g.salt_g == pytest.approx(0.875, abs=0.01)


def test_kilojoules_and_salt_are_converted() -> None:
    res = parse("Typical values per 100g\nEnergy 2000kJ\nFat 22g\nof which saturates 10g\nSalt 0.9g")
    n = res.facts.per_100g
    assert n.energy_kcal == pytest.approx(478, abs=1)
    assert n.saturated_fat_g == 10
    assert n.sodium_mg == 360
    assert any("kJ" in w for w in res.warnings)


def test_kj_and_kcal_on_one_line_prefers_kcal() -> None:
    assert parse("Per 100g\nEnergy 2000kJ / 478kcal\nFat 22g").facts.per_100g.energy_kcal == 478


def test_us_panel_is_normalised_per_100g() -> None:
    text = """Nutrition Facts
Serving size 2/3 cup (55g)
Calories 230
Total Fat 8g 10%
Saturated Fat 1g 5%
Sodium 160mg 7%
Total Carbohydrate 37g 13%
Dietary Fiber 4g 14%
Total Sugars 12g
Includes 10g Added Sugars 20%
Protein 3g"""
    f = parse(text).facts
    assert f.basis == "per_serving"
    assert f.per_serving is not None and f.per_serving.added_sugars_g == 10
    assert f.per_100g.energy_kcal == pytest.approx(418.2, abs=0.1)
    assert f.per_100g.fiber_g == pytest.approx(7.27, abs=0.01)


def test_footnote_table_is_ignored() -> None:
    text = """Serving size 28g\nTotal Fat 8g 12%\nProtein 2g\nCarbohydrate 18g
* Percent Daily Values are based on a 2,000 calorie diet.
Total Fat Less than 65g 80g\nSodium Less than 2,400mg 2,400mg"""
    f = parse(text).facts
    assert f.per_serving is not None and f.per_serving.fat_g == 8
    assert f.per_serving.sodium_mg is None


def test_less_than_and_nil() -> None:
    f = parse("Per 100g\nSugars <0.5g\nFat Nil\nProtein 3g").facts.per_100g
    assert f.sugars_g == 0.25
    assert f.fat_g == 0


def test_g_read_as_9_is_repaired_using_percent_daily_value() -> None:
    f = parse("Serving size 34g\nTotal Fat 79 9%\nTotal Carbohydrate 259 9%\nProtein 1g\nSodium 135mg 6%").facts
    assert f.per_serving is not None
    assert f.per_serving.fat_g == 7
    assert f.per_serving.carbohydrate_g == 25


def test_g_read_as_9_without_percent_on_a_label_with_units() -> None:
    label = "Serving Size 28g\nTotal Fat 8g\nSodium 180mg\nTotal Carbohydrate 189\nDietary Fiber 2g\nProtein 29"
    f = parse(label).facts
    assert f.per_serving is not None
    assert f.per_serving.carbohydrate_g == 18
    assert f.per_serving.protein_g == 2


def test_genuine_unitless_values_are_kept() -> None:
    f = parse("Per 100g\nCarbohydrate (g) 69\nProtein (g) 19\nFat (g) 3").facts.per_100g
    assert f.carbohydrate_g == 69
    assert f.protein_g == 19


def test_calories_separated_from_their_label_are_recovered() -> None:
    text = "Serving size 3 cookies (34g)\n160\nTotal Fat 7g 9%\nTotal Carbohydrate 25g 9%\nProtein 1g\nCalories"
    res = parse(text)
    assert res.facts.per_serving is not None
    assert res.facts.per_serving.energy_kcal == 160
    assert not any("estimated" in w for w in res.warnings)


def test_calories_are_estimated_from_macros_when_missing() -> None:
    res = parse("Per 100g\nFat 10g\nCarbohydrate 50g\nProtein 10g")
    assert res.facts.per_100g.energy_kcal == 330
    assert any("estimated" in w for w in res.warnings)


def test_physically_impossible_values_are_dropped() -> None:
    res = parse("Per 100g\nEnergy 450kcal\nFat 232g\nProtein 5g\nCarbohydrate 60g")
    n = res.facts.per_100g
    assert n.fat_g is None
    assert n.protein_g == 5
    assert any("impossible" in w for w in res.warnings)


def test_per_100g_values_mislabelled_as_serving_are_reverted() -> None:
    res = parse("Serving size 10g\nPer serving\nEnergy 500kcal\nFat 25g\nCarbohydrate 60g\nProtein 7g")
    assert res.facts.basis == "per_100g"
    assert res.facts.per_100g.energy_kcal == 500


def test_ingredient_span_is_not_read_as_nutrition() -> None:
    text = "Ingredients: sugar, salt, fat\nPer 100g\nEnergy 100kcal\nProtein 2g\nFat 1g"
    norm = normalize_text(text)
    start = norm.index("Ingredients")
    end = norm.index("\nPer")
    n = parse_nutrition(norm, exclude=(start, end)).facts.per_100g
    assert n.sugars_g is None
    assert n.salt_g is None


def test_nothing_found() -> None:
    assert not parse("Best before: see top of pack").found_any


def test_liquid_detection() -> None:
    assert parse("Per 100ml\nEnergy 42kcal\nSugars 10.6g").facts.is_liquid
