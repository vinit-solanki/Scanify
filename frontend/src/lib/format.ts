import type { Category, Concern, Mode, Nutrients, Severity } from "./types"

export const MODE_LABEL: Record<Mode, string> = {
  general: "General health",
  diabetes: "Diabetes",
  weight_loss: "Weight loss",
}

export const MODE_SHORT: Record<Mode, string> = { general: "General", diabetes: "Diabetes", weight_loss: "Weight loss" }

export function categoryTone(category: Category | string): "good" | "fair" | "poor" {
  if (category === "Excellent" || category === "Good") return "good"
  if (category === "Fair") return "fair"
  return "poor"
}

/** Text/background classes per score tone, kept in one place for consistency. */
export const TONE = {
  good: { text: "text-emerald-300", bg: "bg-emerald-400/10", ring: "ring-emerald-400/30", stroke: "#34d399" },
  fair: { text: "text-amber-300", bg: "bg-amber-400/10", ring: "ring-amber-400/30", stroke: "#fbbf24" },
  poor: { text: "text-rose-300", bg: "bg-rose-400/10", ring: "ring-rose-400/30", stroke: "#fb7185" },
} as const

export function scoreTone(score: number): "good" | "fair" | "poor" {
  return score >= 60 ? "good" : score >= 40 ? "fair" : "poor"
}

export const SEVERITY_STYLE: Record<Severity, string> = {
  positive: "text-emerald-300",
  info: "text-sky-300",
  low: "text-amber-200",
  medium: "text-amber-300",
  high: "text-rose-300",
}

export const CONCERN_STYLE: Record<Concern, { label: string; className: string }> = {
  none: { label: "No known concern", className: "bg-emerald-400/10 text-emerald-300 ring-emerald-400/20" },
  low: { label: "Low concern", className: "bg-sky-400/10 text-sky-300 ring-sky-400/20" },
  moderate: { label: "Moderate concern", className: "bg-amber-400/10 text-amber-300 ring-amber-400/20" },
  high: { label: "High concern", className: "bg-rose-400/10 text-rose-300 ring-rose-400/20" },
}

export const NUTRI_COLORS: Record<string, string> = {
  A: "bg-[#038141] text-white",
  B: "bg-[#85bb2f] text-white",
  C: "bg-[#fecb02] text-black",
  D: "bg-[#ee8100] text-white",
  E: "bg-[#e63e11] text-white",
}

export const NUTRIENT_ROWS: { key: keyof Nutrients; label: string; unit: string; indent?: boolean }[] = [
  { key: "energy_kcal", label: "Energy", unit: "kcal" },
  { key: "fat_g", label: "Fat", unit: "g" },
  { key: "saturated_fat_g", label: "Saturated fat", unit: "g", indent: true },
  { key: "trans_fat_g", label: "Trans fat", unit: "g", indent: true },
  { key: "carbohydrate_g", label: "Carbohydrate", unit: "g" },
  { key: "sugars_g", label: "Sugars", unit: "g", indent: true },
  { key: "added_sugars_g", label: "Added sugars", unit: "g", indent: true },
  { key: "fiber_g", label: "Fibre", unit: "g" },
  { key: "protein_g", label: "Protein", unit: "g" },
  { key: "salt_g", label: "Salt", unit: "g" },
  { key: "sodium_mg", label: "Sodium", unit: "mg" },
  { key: "cholesterol_mg", label: "Cholesterol", unit: "mg" },
]

export function formatAmount(value: number | null | undefined, unit: string): string {
  if (value === null || value === undefined) return "—"
  const digits = value >= 100 ? 0 : value >= 10 ? 1 : 2
  const rounded = Number(value.toFixed(digits))
  return `${rounded.toLocaleString(undefined, { maximumFractionDigits: digits })} ${unit}`
}

export function formatDate(iso: string, opts: Intl.DateTimeFormatOptions = { dateStyle: "medium" }): string {
  // toLocaleString (not toLocaleDateString) so callers may include timeStyle.
  return new Date(iso).toLocaleString(undefined, opts)
}

export function relativeTime(iso: string, now = Date.now()): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000)
  const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" })
  const steps: [Intl.RelativeTimeFormatUnit, number][] = [
    ["year", 31_536_000],
    ["month", 2_592_000],
    ["week", 604_800],
    ["day", 86_400],
    ["hour", 3_600],
    ["minute", 60],
  ]
  for (const [unit, size] of steps) {
    if (Math.abs(seconds) >= size) return rtf.format(Math.round(seconds / size), unit)
  }
  return "just now"
}

export function teaspoons(grams: number): string {
  return (grams / 4).toFixed(1).replace(/\.0$/, "")
}
