// Mirrors the API contract (backend/app/schemas.py and backend/app/analysis/models.py).

export type Mode = "general" | "diabetes" | "weight_loss"
export type Category = "Excellent" | "Good" | "Fair" | "Poor"
export type Diet = "none" | "vegetarian" | "eggless_vegetarian" | "vegan"
export type Concern = "none" | "low" | "moderate" | "high"
export type Severity = "positive" | "info" | "low" | "medium" | "high"

export interface Nutrients {
  energy_kcal: number | null
  fat_g: number | null
  saturated_fat_g: number | null
  trans_fat_g: number | null
  cholesterol_mg: number | null
  carbohydrate_g: number | null
  sugars_g: number | null
  added_sugars_g: number | null
  fiber_g: number | null
  protein_g: number | null
  sodium_mg: number | null
  salt_g: number | null
}

export interface NutritionFacts {
  basis: "per_100g" | "per_serving" | "unknown"
  serving_size_g: number | null
  serving_size_text: string | null
  is_liquid: boolean
  per_100g: Nutrients
  per_serving: Nutrients | null
}

export interface Ingredient {
  name: string
  percent: number | null
  children: Ingredient[]
}

export interface AllergenHit {
  code: string
  label: string
  matches: string[]
}

export interface Additive {
  code: string | null
  name: string
  category: string
  concern: Concern
  note: string | null
}

export interface ScoreFactor {
  code: string
  label: string
  impact: number
  severity: Severity
  detail: string
}

export interface ScoreResult {
  mode: Mode
  value: number
  category: Category
  verdict: string
  base: number
  factors: ScoreFactor[]
}

export interface AnalysisReport {
  version: string
  mode: Mode
  nutrition: NutritionFacts
  ingredients: { items: Ingredient[]; count: number; text: string | null }
  allergens: { contains: AllergenHit[]; may_contain: AllergenHit[]; alerts: string[] }
  additives: Additive[]
  added_sugars: string[]
  processing: { level: number | null; label: string; markers: string[] }
  diet: {
    vegetarian: boolean | null
    vegan: boolean | null
    contains_egg: boolean | null
    non_vegetarian_sources: string[]
    animal_sources: string[]
    alert: string | null
  }
  nutri_score: { grade: "A" | "B" | "C" | "D" | "E"; points: number; beverage: boolean; partial: boolean } | null
  scores: Record<Mode, ScoreResult>
  confidence: { value: number; level: "high" | "medium" | "low"; missing: string[]; notes: string[] }
  warnings: string[]
}

export interface Explanation {
  status: "pending" | "ready" | "failed"
  source: "ai" | "rules"
  summary: string
  positives: string[]
  concerns: string[]
  tips: string[]
  model: string | null
  generated_at: string | null
}

export interface Preferences {
  default_mode: Mode
  allergens: string[]
  diet: Diet
}

export interface User {
  id: string
  email: string
  full_name: string
  preferences: Preferences
  plan: "free" | "pro"
  plan_status: string
  plan_renews_at: string | null
  created_at: string
}

export interface TokenOut {
  access_token: string
  token_type: "bearer"
  expires_in: number
  user: User
}

export interface Usage {
  plan: string
  plan_name: string
  scans_used: number
  scans_limit: number
  period_start: string
  period_end: string
}

export interface ScanSummary {
  id: string
  title: string
  source: "image" | "text"
  mode: Mode
  score: number
  category: Category
  nutri_grade: string | null
  processing_level: number | null
  confidence: number
  is_favorite: boolean
  created_at: string
  top_concern: string | null
  alerts: number
}

export interface Scan extends ScanSummary {
  raw_text: string
  report: AnalysisReport
  explanation: Explanation
  updated_at: string
}

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface Stats {
  total_scans: number
  scans_this_month: number
  average_score: number | null
  favorites: number
  categories: Record<string, number>
  nutri_grades: Record<string, number>
  modes: Record<string, number>
  top_concerns: { label: string; count: number }[]
  recent_scores: { id: string; title: string; score: number; category: Category; created_at: string }[]
  usage: Usage
}

export interface Plan {
  id: "free" | "pro"
  name: string
  price_monthly: number
  currency: string
  monthly_scans: number
  features: string[]
}

export interface Meta {
  app_name: string
  version: string
  features: {
    ocr: boolean
    ai_explanations: boolean
    billing: boolean
    billing_simulated: boolean
    password_reset_email: boolean
  }
  modes: { id: Mode; label: string; description: string }[]
  allergens: { id: string; label: string }[]
  diets: { id: Diet; label: string }[]
  plans: Plan[]
  limits: { max_upload_mb: number; max_text_chars: number; demo_scans_per_hour: number }
}

export interface Subscription {
  plan: "free" | "pro"
  status: string
  renews_at: string | null
  billing_mode: "stripe" | "simulated" | "disabled"
  usage: Usage
}

export interface DemoResult {
  report: AnalysisReport
  explanation: Explanation
  raw_text: string
}
