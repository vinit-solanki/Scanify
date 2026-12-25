"""Explainable, mode-aware health scoring.

Every product starts from a neutral baseline and each rule adds or removes points with a
human-readable reason, so the UI can show exactly *why* a product scored what it did.
Nutrient rules are smooth (piecewise-linear) rather than step functions, so 10.1 g of
sugar and 9.9 g of sugar no longer land in different buckets.

Each mode is a separate rule table:

* general      - balanced profile, close in spirit to Nutri-Score
* diabetes     - sugars, net carbohydrates, refined/high-GI ingredients, fibre
* weight_loss  - energy density, protein density, fibre, sugar and fat
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from app.analysis.models import (
    MODE_LABELS,
    Additive,
    Category,
    Mode,
    Nutrients,
    NutriScore,
    ProcessingInfo,
    ScoreFactor,
    ScoreResult,
)

Curve = Sequence[tuple[float, float]]

BASELINE = 70
INGREDIENTS_ONLY_BASELINE = 62


def interpolate(value: float, curve: Curve) -> float:
    if value <= curve[0][0]:
        return curve[0][1]
    for (x0, y0), (x1, y1) in zip(curve, curve[1:], strict=False):
        if value <= x1:
            return y0 + (y1 - y0) * (value - x0) / (x1 - x0)
    return curve[-1][1]


@dataclass(frozen=True)
class NutrientRule:
    code: str
    label: str
    field: str  # Nutrients attribute, or "net_carbs" / "protein_share"
    unit: str
    curve: Curve
    liquid_curve: Curve | None = None
    sugar_rule: bool = False


@dataclass
class ScoringInput:
    n: Nutrients
    is_liquid: bool
    has_nutrition: bool
    has_ingredients: bool
    first_ingredients: list[str] = field(default_factory=list)
    added_sugars: list[str] = field(default_factory=list)
    first_is_sugar: bool = False
    second_is_sugar: bool = False
    first_grain: str | None = None  # "whole" | "refined"
    high_gi_carbs: list[str] = field(default_factory=list)
    trans_sources: list[str] = field(default_factory=list)
    palm_oil: bool = False
    processing: ProcessingInfo = field(default_factory=ProcessingInfo)
    additives: list[Additive] = field(default_factory=list)
    nutri_score: NutriScore | None = None


_TRANS = NutrientRule("trans_fat", "Trans fat", "trans_fat_g", "g", [(0.2, 0), (0.5, -6), (2, -14)])

RULES: dict[Mode, list[NutrientRule]] = {
    "general": [
        NutrientRule(
            "energy",
            "Calories",
            "energy_kcal",
            "kcal",
            [(0, 4), (150, 2), (250, 0), (400, -6), (550, -12)],
            [(0, 3), (20, 0), (45, -8), (70, -14)],
        ),
        NutrientRule(
            "sugars",
            "Sugars",
            "sugars_g",
            "g",
            [(0, 4), (5, 2), (10, 0), (22.5, -10), (45, -18)],
            [(0, 4), (2.5, 0), (5, -8), (8, -14), (12, -20)],
            sugar_rule=True,
        ),
        NutrientRule(
            "saturated_fat", "Saturated fat", "saturated_fat_g", "g", [(0, 2), (1.5, 0), (5, -5), (10, -12), (20, -16)]
        ),
        # Mild on purpose: saturated fat and calories already carry most of the weight.
        NutrientRule("fat", "Fat", "fat_g", "g", [(3, 0), (17.5, -2), (30, -5), (50, -8)]),
        NutrientRule("sodium", "Sodium", "sodium_mg", "mg", [(0, 2), (120, 0), (400, -5), (600, -9), (1200, -15)]),
        _TRANS,
        NutrientRule("fiber", "Fibre", "fiber_g", "g", [(0, 0), (3, 3), (6, 7), (10, 9)]),
        NutrientRule("protein", "Protein", "protein_g", "g", [(0, 0), (5, 2), (10, 5), (20, 8)]),
    ],
    "diabetes": [
        NutrientRule(
            "sugars",
            "Sugars",
            "sugars_g",
            "g",
            [(0, 6), (2.5, 3), (5, 0), (10, -10), (22.5, -22), (45, -30)],
            [(0, 6), (1, 0), (2.5, -8), (5, -18), (10, -28)],
            sugar_rule=True,
        ),
        NutrientRule(
            "net_carbs",
            "Net carbohydrates",
            "net_carbs",
            "g",
            [(0, 4), (10, 2), (20, 0), (40, -8), (60, -14), (80, -18)],
            [(0, 3), (3, 0), (8, -8), (12, -14)],
        ),
        NutrientRule(
            "saturated_fat", "Saturated fat", "saturated_fat_g", "g", [(0, 1), (1.5, 0), (5, -4), (10, -9), (20, -12)]
        ),
        NutrientRule("sodium", "Sodium", "sodium_mg", "mg", [(0, 1), (120, 0), (400, -4), (600, -7), (1200, -12)]),
        NutrientRule(
            "energy",
            "Calories",
            "energy_kcal",
            "kcal",
            [(0, 2), (150, 1), (250, 0), (400, -3), (550, -6)],
            [(0, 2), (20, 0), (45, -4), (70, -7)],
        ),
        _TRANS,
        NutrientRule("fiber", "Fibre", "fiber_g", "g", [(0, 0), (3, 3), (6, 7), (10, 10)]),
        NutrientRule("protein", "Protein", "protein_g", "g", [(0, 0), (10, 3), (20, 5)]),
    ],
    "weight_loss": [
        NutrientRule(
            "energy",
            "Calories",
            "energy_kcal",
            "kcal",
            [(0, 8), (100, 5), (200, 0), (300, -8), (400, -14), (550, -22)],
            [(0, 5), (15, 2), (30, -3), (50, -10), (70, -16)],
        ),
        NutrientRule(
            "sugars",
            "Sugars",
            "sugars_g",
            "g",
            [(0, 3), (5, 0), (12, -8), (25, -14), (45, -18)],
            [(0, 3), (2.5, 0), (5, -8), (10, -16)],
            sugar_rule=True,
        ),
        NutrientRule("fat", "Fat", "fat_g", "g", [(0, 2), (3, 0), (10, -3), (20, -10), (35, -14)]),
        NutrientRule("saturated_fat", "Saturated fat", "saturated_fat_g", "g", [(1.5, 0), (5, -3), (10, -6)]),
        NutrientRule("sodium", "Sodium", "sodium_mg", "mg", [(0, 1), (120, 0), (600, -5), (1200, -9)]),
        _TRANS,
        NutrientRule(
            "protein_share", "Protein density", "protein_share", "% of calories", [(0, 0), (10, 0), (20, 5), (35, 10)]
        ),
        NutrientRule("fiber", "Fibre", "fiber_g", "g", [(0, 0), (3, 3), (6, 7), (10, 9)]),
    ],
}

# Ingredient-level rule weights per mode.
_W: dict[str, dict[Mode, float]] = {
    "ultra_processed": {"general": -10, "diabetes": -8, "weight_loss": -10},
    "minimally_processed": {"general": 5, "diabetes": 4, "weight_loss": 4},
    "sugar_first": {"general": -6, "diabetes": -10, "weight_loss": -6},
    "sugar_second": {"general": -3, "diabetes": -5, "weight_loss": -3},
    "many_sugars": {"general": -4, "diabetes": -8, "weight_loss": -4},
    "refined_first": {"general": -4, "diabetes": -6, "weight_loss": -5},
    "whole_first": {"general": 4, "diabetes": 5, "weight_loss": 3},
    "high_gi": {"general": 0, "diabetes": -4, "weight_loss": -2},
    "trans_source": {"general": -10, "diabetes": -8, "weight_loss": -8},
    "palm_oil": {"general": -2, "diabetes": -1, "weight_loss": -1},
    "sweetener_liquid": {"general": -8, "diabetes": -2, "weight_loss": -3},
}


def _severity(impact: float) -> str:
    if impact > 0:
        return "positive"
    if impact <= -12:
        return "high"
    if impact <= -6:
        return "medium"
    if impact < 0:
        return "low"
    return "info"


def _fmt(value: float) -> str:
    return f"{value:.0f}" if value >= 10 or float(value).is_integer() else f"{value:.1f}"


def _value_for(rule: NutrientRule, n: Nutrients) -> float | None:
    if rule.field == "net_carbs":
        if n.carbohydrate_g is None:
            return None
        return max(0.0, n.carbohydrate_g - (n.fiber_g or 0))
    if rule.field == "protein_share":
        if n.protein_g is None or not n.energy_kcal:
            return None
        return min(100.0, n.protein_g * 4 / n.energy_kcal * 100)
    return getattr(n, rule.field)


def _nutrient_factor(rule: NutrientRule, inp: ScoringInput, mode: Mode) -> ScoreFactor | None:
    value = _value_for(rule, inp.n)
    if value is None:
        return None
    curve = rule.liquid_curve if (inp.is_liquid and rule.liquid_curve) else rule.curve
    impact = interpolate(value, curve)
    basis = "100 ml" if inp.is_liquid else "100 g"
    detail_value = f"{_fmt(value)}{'%' if rule.unit.startswith('%') else ' ' + rule.unit}"
    detail = f"{detail_value} per {basis}" if not rule.unit.startswith("%") else f"{detail_value} from protein"

    if rule.sugar_rule and impact < 0 and inp.has_ingredients and not inp.added_sugars:
        # Sugars with no added-sugar ingredient are naturally occurring (milk, fruit).
        impact *= 0.6 if mode == "diabetes" else 0.5
        detail += " (no added sugar found, so likely natural)"

    if abs(impact) < 0.5:
        return None
    if rule.code in ("fiber", "protein", "protein_share"):
        grade = "Excellent" if impact >= 6 else "Good" if impact >= 3 else "Some"
        label = f"{grade} {rule.label.lower()}"
    elif impact < 0:
        label = f"{'Very high' if impact <= -12 else 'High' if impact <= -5 else 'Moderate'} {rule.label.lower()}"
    else:
        label = f"Low {rule.label.lower()}"
    return ScoreFactor(code=rule.code, label=label, impact=round(impact, 1), severity=_severity(impact), detail=detail)  # type: ignore[arg-type]


def _ingredient_factors(inp: ScoringInput, mode: Mode) -> list[ScoreFactor]:
    out: list[ScoreFactor] = []

    def add(code: str, label: str, impact: float, detail: str) -> None:
        if impact:
            out.append(ScoreFactor(code=code, label=label, impact=impact, severity=_severity(impact), detail=detail))  # type: ignore[arg-type]

    if inp.processing.level == 4:
        markers = ", ".join(inp.processing.markers[:4])
        add("ultra_processed", "Ultra-processed", _W["ultra_processed"][mode], f"Contains {markers}.")
    elif inp.processing.level == 1:
        add(
            "minimally_processed",
            "Minimally processed",
            _W["minimally_processed"][mode],
            "Short list of whole ingredients.",
        )

    if inp.first_is_sugar:
        add(
            "sugar_first",
            "Sugar is the main ingredient",
            _W["sugar_first"][mode],
            f"'{inp.first_ingredients[0]}' is listed first, so it is the largest ingredient by weight.",
        )
    elif inp.second_is_sugar and len(inp.first_ingredients) > 1:
        add(
            "sugar_second",
            "Sugar is a major ingredient",
            _W["sugar_second"][mode],
            f"'{inp.first_ingredients[1]}' is the second ingredient by weight.",
        )
    if len(inp.added_sugars) >= 3:
        add(
            "many_sugars",
            "Several added sugars",
            _W["many_sugars"][mode],
            f"{len(inp.added_sugars)} kinds of sugar: {', '.join(inp.added_sugars[:5])}.",
        )

    if inp.first_grain == "refined":
        add(
            "refined_first",
            "Refined flour base",
            _W["refined_first"][mode],
            f"Main ingredient is refined flour ('{inp.first_ingredients[0]}').",
        )
    elif inp.first_grain == "whole":
        add(
            "whole_first",
            "Whole-grain base",
            _W["whole_first"][mode],
            f"Main ingredient is a whole grain ('{inp.first_ingredients[0]}').",
        )

    if inp.high_gi_carbs and _W["high_gi"][mode]:
        add(
            "high_gi",
            "Fast-digesting carbohydrates",
            _W["high_gi"][mode],
            f"Contains {', '.join(inp.high_gi_carbs[:3])}, which can raise blood sugar quickly.",
        )

    trans_known = inp.n.trans_fat_g is not None and inp.n.trans_fat_g > 0.2
    if inp.trans_sources and not trans_known:
        partial = any("partially" in s or "vanaspati" in s for s in inp.trans_sources)
        impact = _W["trans_source"][mode] if partial else _W["trans_source"][mode] / 2
        add(
            "trans_source",
            "Possible trans fats",
            impact,
            f"Contains {', '.join(inp.trans_sources[:2])}, a common source of trans fats.",
        )
    if inp.palm_oil:
        add("palm_oil", "Palm oil", _W["palm_oil"][mode], "High in saturated fat; often a sign of a processed snack.")

    concern_impact = {"high": -8, "moderate": -3}
    flagged = [a for a in inp.additives if a.concern in concern_impact]
    if flagged:
        total = max(-14, sum(concern_impact[a.concern] for a in flagged))
        names = ", ".join(f"{a.name} ({a.code})" for a in flagged[:3])
        add("additives_of_concern", "Additives of concern", total, f"{names}.")

    if inp.is_liquid and "non-sugar sweeteners" in inp.processing.markers:
        add(
            "sweetened_drink",
            "Artificially sweetened drink",
            _W["sweetener_liquid"][mode],
            "Non-sugar sweeteners keep calories down but maintain a taste for sweetness.",
        )
    return out


def _soft_floor(raw: float, knee: float = 20.0) -> float:
    """Compress scores below ``knee`` exponentially so very poor products stay ranked
    (a raw -20 and a raw 0 no longer both show as 0)."""
    if raw >= knee:
        return raw
    return knee * math.exp((raw - knee) / knee)


def category_for(score: float) -> Category:
    if score >= 80:
        return "Excellent"
    if score >= 60:
        return "Good"
    if score >= 40:
        return "Fair"
    return "Poor"


_VERDICTS: dict[Mode, dict[str, str]] = {
    "general": {
        "Excellent": "Great for regular use",
        "Good": "A good everyday choice",
        "Fair": "Okay occasionally",
        "Poor": "Best limited or avoided",
    },
    "diabetes": {
        "Excellent": "Diabetes-friendly choice",
        "Good": "Reasonable in normal portions",
        "Fair": "Watch the portion; may raise blood sugar",
        "Poor": "Not recommended for blood-sugar control",
    },
    "weight_loss": {
        "Excellent": "Great fit for weight loss",
        "Good": "Fits a calorie-aware diet",
        "Fair": "Fine in small portions",
        "Poor": "Calorie-dense; hard to fit a deficit",
    },
}


def score_mode(inp: ScoringInput, mode: Mode) -> ScoreResult:
    base = BASELINE if inp.has_nutrition else INGREDIENTS_ONLY_BASELINE
    factors: list[ScoreFactor] = []
    if inp.has_nutrition:
        for rule in RULES[mode]:
            f = _nutrient_factor(rule, inp, mode)
            if f:
                factors.append(f)
    else:
        factors.append(
            ScoreFactor(
                code="no_nutrition",
                label="No nutrition table found",
                impact=0,
                severity="info",
                detail="Score is based on the ingredient list only.",
            )
        )
    if inp.has_ingredients:
        factors.extend(_ingredient_factors(inp, mode))

    raw = base + sum(f.impact for f in factors)
    # A product with any severe red flag cannot be rated Excellent.
    if any(f.severity == "high" for f in factors):
        raw = min(raw, 79)
    if not inp.has_nutrition:
        raw = min(raw, 79)
    value = int(round(_soft_floor(min(100.0, raw))))
    category = category_for(value)
    factors.sort(key=lambda f: (f.impact >= 0, -abs(f.impact) if f.impact < 0 else -f.impact))
    return ScoreResult(
        mode=mode,
        value=value,
        category=category,
        verdict=_VERDICTS[mode][category],
        base=base,
        factors=factors,
    )


def mode_label(mode: str) -> str:
    return MODE_LABELS.get(mode, mode)
