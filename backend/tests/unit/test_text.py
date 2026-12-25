import pytest

from app.analysis.text import contains_term, nice_case, normalize_text


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Protein 1Og", "Protein 10g"),
        ("Fat O.5g", "Fat 0.5g"),
        ("Cholesterol Omg", "Cholesterol 0mg"),
        ("Trans Fat Og", "Trans Fat 0g"),
        ("Sodium 120 rng", "Sodium 120mg"),
        ("Fat 0,5 g", "Fat 0.5 g"),
        ("Sodium 1,200 mg", "Sodium 1200 mg"),
        ("Protein 5 gm", "Protein 5g"),
        ("Codes (322,471)", "Codes (322,471)"),
        ("Omega 3", "Omega 3"),
    ],
)
def test_normalize_repairs_common_ocr_errors(raw: str, expected: str) -> None:
    assert normalize_text(raw) == expected


def test_normalize_collapses_blank_runs_and_dashes() -> None:
    assert normalize_text("a\n\n\n\nb – c") == "a\n\nb - c"


def test_contains_term_is_whole_word() -> None:
    assert contains_term("Coconut oil", "coconut")
    assert not contains_term("Coconut oil", "nut")


def test_nice_case() -> None:
    assert nice_case("WHEAT FLOUR") == "Wheat flour"
    assert nice_case("whole Corn") == "Whole Corn"
