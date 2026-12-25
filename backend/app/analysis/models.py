"""The analysis report contract. These models are returned by the API as-is."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["general", "diabetes", "weight_loss"]
MODES: tuple[Mode, ...] = ("general", "diabetes", "weight_loss")
MODE_LABELS: dict[str, str] = {"general": "General", "diabetes": "Diabetes", "weight_loss": "Weight loss"}

Diet = Literal["none", "vegetarian", "eggless_vegetarian", "vegan"]
Concern = Literal["none", "low", "moderate", "high"]
Category = Literal["Excellent", "Good", "Fair", "Poor"]


class Nutrients(BaseModel):
    energy_kcal: float | None = None
    fat_g: float | None = None
    saturated_fat_g: float | None = None
    trans_fat_g: float | None = None
    cholesterol_mg: float | None = None
    carbohydrate_g: float | None = None
    sugars_g: float | None = None
    added_sugars_g: float | None = None
    fiber_g: float | None = None
    protein_g: float | None = None
    sodium_mg: float | None = None
    salt_g: float | None = None

    def present(self) -> list[str]:
        return [k for k, v in self.model_dump().items() if v is not None]


class NutritionFacts(BaseModel):
    basis: Literal["per_100g", "per_serving", "unknown"] = "unknown"
    serving_size_g: float | None = None
    serving_size_text: str | None = None
    is_liquid: bool = False
    per_100g: Nutrients = Field(default_factory=Nutrients)
    per_serving: Nutrients | None = None


class Ingredient(BaseModel):
    name: str
    percent: float | None = None
    children: list[Ingredient] = Field(default_factory=list)


class IngredientsInfo(BaseModel):
    items: list[Ingredient] = Field(default_factory=list)
    count: int = 0
    text: str | None = None


class AllergenHit(BaseModel):
    code: str
    label: str
    matches: list[str] = Field(default_factory=list)


class AllergenInfo(BaseModel):
    contains: list[AllergenHit] = Field(default_factory=list)
    may_contain: list[AllergenHit] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)  # allergen codes the user asked to be warned about


class Additive(BaseModel):
    code: str | None = None
    name: str
    category: str
    concern: Concern = "none"
    note: str | None = None


class ProcessingInfo(BaseModel):
    level: int | None = None  # NOVA-style estimate, 1 (unprocessed) .. 4 (ultra-processed)
    label: str = "Unknown"
    markers: list[str] = Field(default_factory=list)


class DietInfo(BaseModel):
    vegetarian: bool | None = None
    vegan: bool | None = None
    contains_egg: bool | None = None
    non_vegetarian_sources: list[str] = Field(default_factory=list)
    animal_sources: list[str] = Field(default_factory=list)
    alert: str | None = None  # set when the product conflicts with the user's diet preference


class NutriScore(BaseModel):
    grade: Literal["A", "B", "C", "D", "E"]
    points: int
    beverage: bool = False
    partial: bool = False
    components: dict[str, int] = Field(default_factory=dict)


class ScoreFactor(BaseModel):
    code: str
    label: str
    impact: float
    severity: Literal["positive", "info", "low", "medium", "high"]
    detail: str


class ScoreResult(BaseModel):
    mode: Mode
    value: int
    category: Category
    verdict: str
    base: int
    factors: list[ScoreFactor] = Field(default_factory=list)


class Confidence(BaseModel):
    value: float
    level: Literal["high", "medium", "low"]
    missing: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class AnalysisReport(BaseModel):
    version: str = "2.0"
    mode: Mode
    nutrition: NutritionFacts
    ingredients: IngredientsInfo
    allergens: AllergenInfo
    additives: list[Additive] = Field(default_factory=list)
    added_sugars: list[str] = Field(default_factory=list)
    processing: ProcessingInfo
    diet: DietInfo
    nutri_score: NutriScore | None = None
    scores: dict[Mode, ScoreResult]
    confidence: Confidence
    warnings: list[str] = Field(default_factory=list)

    @property
    def score(self) -> ScoreResult:
        return self.scores[self.mode]


class Explanation(BaseModel):
    status: Literal["pending", "ready", "failed"] = "ready"
    source: Literal["ai", "rules"] = "rules"
    summary: str = ""
    positives: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    tips: list[str] = Field(default_factory=list)
    model: str | None = None
    generated_at: datetime | None = None


class AnalysisProfile(BaseModel):
    """The personal context an analysis is run with."""

    allergens: list[str] = Field(default_factory=list)
    diet: Diet = "none"
