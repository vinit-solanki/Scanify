from app.analysis import detect
from app.analysis.ingredients import parse_ingredients
from app.analysis.models import AnalysisProfile


def ingredients(text: str):
    return parse_ingredients("Ingredients: " + text)[0]


def allergen_codes(text: str, full: str | None = None, profile: AnalysisProfile | None = None):
    info = ingredients(text)
    _, bases = detect.detect_additives(info)
    return detect.detect_allergens(info, full or ("Ingredients: " + text), bases, profile)


def test_allergens_respect_exclusions() -> None:
    hits = allergen_codes("cocoa butter, coconut oil, peanuts, wheat flour")
    codes = {h.code for h in hits.contains}
    assert "peanuts" in codes and "gluten" in codes
    assert "milk" not in codes  # cocoa butter is not dairy
    assert "tree_nuts" not in codes  # coconut is not a tree nut for labelling


def test_may_contain_statement() -> None:
    full = "Ingredients: sugar, cocoa mass. May contain traces of nuts and milk."
    hits = allergen_codes("sugar, cocoa mass", full)
    assert {h.code for h in hits.may_contain} >= {"tree_nuts", "milk"}


def test_profile_allergen_alerts() -> None:
    hits = allergen_codes("milk chocolate, sugar", profile=AnalysisProfile(allergens=["milk"]))
    assert hits.alerts == ["milk"]


def test_additives_by_code_ins_and_name() -> None:
    info = ingredients("sugar, colour (E150d), raising agent (INS 500(ii)), monosodium glutamate, Red 40")
    additives, _ = detect.detect_additives(info)
    codes = {a.code for a in additives}
    assert {"E150d", "E500ii", "E621", "E129"} <= codes
    caramel = next(a for a in additives if a.code == "E150d")
    assert caramel.concern in ("low", "moderate", "high", "none")


def test_bare_numbers_need_additive_context() -> None:
    info = ingredients("wheat flour (70%), sugar 25, emulsifier (322)")
    additives, _ = detect.detect_additives(info)
    assert {a.code for a in additives} == {"E322"}


def test_added_sugars_and_processing() -> None:
    info = ingredients("whole grain oats, sugar, corn syrup, salt, natural flavor")
    assert set(detect.detect_added_sugars(info)) == {"sugar", "corn syrup"}
    additives, _ = detect.detect_additives(info)
    assert detect.estimate_processing(info, additives).level == 4


def test_minimally_processed() -> None:
    info = ingredients("rolled oats")
    assert detect.estimate_processing(info, []).level == 1


def test_diet_classification() -> None:
    def diet(text: str):
        info = ingredients(text)
        _, bases = detect.detect_additives(info)
        return detect.classify_diet(info, bases, None)

    assert diet("wheat flour, sugar, salt").vegan is True
    milk = diet("wheat flour, milk solids")
    assert milk.vegetarian is True and milk.vegan is False
    chicken = diet("chicken, salt")
    assert chicken.vegetarian is False
    egg = diet("flour, egg")
    assert egg.contains_egg is True
    assert diet("coconut milk, peanut butter").vegan is True
