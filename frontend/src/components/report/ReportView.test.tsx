import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"
import type { AnalysisReport, Explanation, Mode, ScoreResult } from "@/lib/types"
import { ReportView } from "./ReportView"

const score = (mode: Mode, value: number, category: ScoreResult["category"]): ScoreResult => ({
  mode,
  value,
  category,
  verdict: `${category} choice`,
  base: 70,
  factors: [{ code: "sugars", label: "High sugars", impact: -12, severity: "high", detail: "28 g per 100 g" }],
})

const report: AnalysisReport = {
  version: "2.0",
  mode: "general",
  nutrition: {
    basis: "per_100g",
    serving_size_g: 30,
    serving_size_text: "30 g",
    is_liquid: false,
    per_100g: {
      energy_kcal: 512, fat_g: 25, saturated_fat_g: 12, trans_fat_g: null, cholesterol_mg: null, carbohydrate_g: 64,
      sugars_g: 28, added_sugars_g: null, fiber_g: null, protein_g: 6.2, sodium_mg: 350, salt_g: 0.88,
    },
    per_serving: null,
  },
  ingredients: { items: [{ name: "Wheat flour", percent: null, children: [] }, { name: "Sugar", percent: null, children: [] }], count: 2, text: null },
  allergens: { contains: [{ code: "gluten", label: "Gluten", matches: ["wheat"] }], may_contain: [], alerts: ["gluten"] },
  additives: [{ code: "E322", name: "Lecithins", category: "emulsifier", concern: "none", note: null }],
  added_sugars: ["sugar"],
  processing: { level: 4, label: "Ultra-processed", markers: ["emulsifiers"] },
  diet: { vegetarian: true, vegan: true, contains_egg: false, non_vegetarian_sources: [], animal_sources: [], alert: null },
  nutri_score: { grade: "E", points: 25, beverage: false, partial: false },
  scores: { general: score("general", 14, "Poor"), diabetes: score("diabetes", 6, "Poor"), weight_loss: score("weight_loss", 62, "Good") },
  confidence: { value: 0.95, level: "high", missing: [], notes: [] },
  warnings: [],
}

const explanation: Explanation = {
  status: "ready", source: "rules", summary: "A treat, not a staple.", positives: [], concerns: ["High sugars"], tips: [], model: null, generated_at: null,
}

describe("ReportView", () => {
  afterEach(cleanup)

  it("shows the score, verdict, personal alert and nutrition", () => {
    render(<ReportView report={report} explanation={explanation} mode="general" onModeChange={() => {}} />)
    expect(screen.getByRole("img", { name: /Score 14 out of 100/ })).toBeTruthy()
    expect(screen.getByText("Poor choice")).toBeTruthy()
    expect(screen.getByRole("alert").textContent).toMatch(/Contains your allergen: Gluten/)
    expect(screen.getByText("512 kcal")).toBeTruthy()
    expect(screen.getByText("A treat, not a staple.")).toBeTruthy()
  })

  it("switches goals from the tabs", () => {
    const onModeChange = vi.fn()
    render(<ReportView report={report} explanation={explanation} mode="general" onModeChange={onModeChange} />)
    fireEvent.click(screen.getByRole("tab", { name: /Weight loss/ }))
    expect(onModeChange).toHaveBeenCalledWith("weight_loss")
  })
})
