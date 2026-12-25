from app.analysis.ingredients import flatten, parse_ingredients
from app.analysis.text import normalize_text
from tests.conftest import BISCUIT_LABEL


def test_top_level_split_nested_and_percent() -> None:
    info, span = parse_ingredients(normalize_text(BISCUIT_LABEL))
    names = [i.name for i in info.items]
    assert names[:5] == ["Refined Wheat Flour", "Sugar", "Palm Oil", "Cocoa Solids", "Invert Sugar Syrup"]
    cocoa = info.items[3]
    assert cocoa.percent == 4
    raising = next(i for i in info.items if i.name == "Raising Agents")
    assert [c.name for c in raising.children] == ["503(ii)", "500(ii)"]
    assert span is not None
    assert "Contains" not in " ".join(flatten(info.items))


def test_section_stops_at_contains_and_allergen_statements() -> None:
    info, _ = parse_ingredients("Ingredients: oats, honey. Contains: gluten.\nStore in a cool place.")
    assert [i.name for i in info.items] == ["Oats", "Honey"]


def test_no_ingredient_section() -> None:
    info, span = parse_ingredients("Energy 100 kcal")
    assert info.items == []
    assert span is None


def test_all_caps_is_sentence_cased() -> None:
    info, _ = parse_ingredients("INGREDIENTS: WHOLE GRAIN OATS, SUGAR.")
    assert [i.name for i in info.items] == ["Whole grain oats", "Sugar"]
