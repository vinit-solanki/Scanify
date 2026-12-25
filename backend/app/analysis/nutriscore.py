"""Nutri-Score (2017 algorithm) for general foods and beverages.

The 2017 thresholds are public (Santé publique France). Cheese and added-fat special cases
are not modelled; results are labelled "estimate" in the UI.
"""

from __future__ import annotations

from bisect import bisect_right

from app.analysis.models import Nutrients, NutriScore

# Points = number of thresholds the value strictly exceeds.
_ENERGY_KJ = [335, 670, 1005, 1340, 1675, 2010, 2345, 2680, 3015, 3350]
_SUGARS = [4.5, 9, 13.5, 18, 22.5, 27, 31, 36, 40, 45]
_SAT_FAT = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
_SODIUM = [90, 180, 270, 360, 450, 540, 630, 720, 810, 900]
_FIBER = [0.9, 1.9, 2.8, 3.7, 4.7]
_PROTEIN = [1.6, 3.2, 4.8, 6.4, 8.0]

_BEV_ENERGY_KJ = [0, 30, 60, 90, 120, 150, 180, 210, 240, 270]
_BEV_SUGARS = [0, 1.5, 3, 4.5, 6, 7.5, 9, 10.5, 12, 13.5]


def _points(value: float | None, thresholds: list[float]) -> int:
    if value is None:
        return 0
    # Strictly greater than a threshold earns its point.
    return bisect_right([t + 1e-9 for t in thresholds], value)


def _fruit_points(pct: float, beverage: bool) -> int:
    if beverage:
        return 10 if pct > 80 else 4 if pct > 60 else 2 if pct > 40 else 0
    return 5 if pct > 80 else 2 if pct > 60 else 1 if pct > 40 else 0


def compute_nutri_score(n: Nutrients, *, beverage: bool, fruit_veg_pct: float = 0.0) -> NutriScore | None:
    required = [n.energy_kcal, n.sugars_g, n.saturated_fat_g, n.sodium_mg]
    present = sum(v is not None for v in required)
    if n.energy_kcal is None or present < 3:
        return None
    energy_kj = n.energy_kcal * 4.184

    negative = {
        "energy": _points(energy_kj, _BEV_ENERGY_KJ if beverage else _ENERGY_KJ),
        "sugars": _points(n.sugars_g, _BEV_SUGARS if beverage else _SUGARS),
        "saturated_fat": _points(n.saturated_fat_g, _SAT_FAT),
        "sodium": _points(n.sodium_mg, _SODIUM),
    }
    fruit = _fruit_points(fruit_veg_pct, beverage)
    positive = {
        "fruit_veg_nuts": fruit,
        "fiber": _points(n.fiber_g, _FIBER),
        "protein": _points(n.protein_g, _PROTEIN),
    }
    n_points = sum(negative.values())
    if n_points >= 11 and fruit < 5 and not beverage:
        total = n_points - positive["fruit_veg_nuts"] - positive["fiber"]
    else:
        total = n_points - sum(positive.values())

    if beverage:
        # Grade A is reserved for plain water, which a label scan cannot tell apart reliably.
        grade = "B" if total <= 1 else "C" if total <= 5 else "D" if total <= 9 else "E"
    else:
        grade = "A" if total <= -1 else "B" if total <= 2 else "C" if total <= 10 else "D" if total <= 18 else "E"

    return NutriScore(
        grade=grade,  # type: ignore[arg-type]
        points=total,
        beverage=beverage,
        partial=present < 4,
        components={**{f"-{k}": v for k, v in negative.items()}, **{f"+{k}": v for k, v in positive.items()}},
    )
