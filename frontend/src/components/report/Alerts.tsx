import { AlertTriangle, Leaf, ShieldAlert } from "lucide-react"
import type { ReactNode } from "react"
import type { AnalysisReport } from "@/lib/types"
import { cn } from "@/lib/utils"

/** Personal alerts (the user's allergens and diet) shown above everything else. */
export function PersonalAlerts({ report }: { report: AnalysisReport }) {
  const { allergens, diet } = report
  const alertLabels = allergens.contains
    .filter((a) => allergens.alerts.includes(a.code))
    .map((a) => a.label)
  const mayLabels = allergens.may_contain.filter((a) => allergens.alerts.includes(a.code)).map((a) => a.label)
  if (!alertLabels.length && !mayLabels.length && !diet.alert) return null
  return (
    <div role="alert" className="space-y-2 rounded-xl border border-rose-400/30 bg-rose-500/10 p-4 text-sm text-rose-100">
      {alertLabels.length ? (
        <p className="flex items-start gap-2">
          <ShieldAlert className="mt-0.5 size-4 shrink-0" />
          <span>
            <strong>Contains your allergen{alertLabels.length > 1 ? "s" : ""}:</strong> {alertLabels.join(", ")}
          </span>
        </p>
      ) : null}
      {mayLabels.length ? (
        <p className="flex items-start gap-2">
          <AlertTriangle className="mt-0.5 size-4 shrink-0" />
          <span>
            <strong>May contain:</strong> {mayLabels.join(", ")}
          </span>
        </p>
      ) : null}
      {diet.alert ? (
        <p className="flex items-start gap-2">
          <Leaf className="mt-0.5 size-4 shrink-0" />
          <span>{diet.alert}</span>
        </p>
      ) : null}
    </div>
  )
}

function Tag({ children, tone }: { children: ReactNode; tone: "warn" | "ok" | "muted" }) {
  return (
    <span
      className={cn(
        "rounded-full px-2.5 py-1 text-xs ring-1",
        tone === "warn" && "bg-amber-400/10 text-amber-200 ring-amber-400/25",
        tone === "ok" && "bg-emerald-400/10 text-emerald-200 ring-emerald-400/25",
        tone === "muted" && "bg-white/5 text-muted-foreground ring-white/10",
      )}
    >
      {children}
    </span>
  )
}

export function AllergenDietSummary({ report }: { report: AnalysisReport }) {
  const { allergens, diet } = report
  return (
    <div className="space-y-4 text-sm">
      <div className="space-y-2">
        <div className="text-xs font-medium text-muted-foreground">Contains</div>
        <div className="flex flex-wrap gap-2">
          {allergens.contains.length ? (
            allergens.contains.map((a) => (
              <Tag key={a.code} tone="warn">
                <span title={a.matches.join(", ")}>{a.label}</span>
              </Tag>
            ))
          ) : (
            <Tag tone="muted">None of the 14 major allergens detected</Tag>
          )}
        </div>
      </div>
      {allergens.may_contain.length ? (
        <div className="space-y-2">
          <div className="text-xs font-medium text-muted-foreground">May contain (cross-contamination)</div>
          <div className="flex flex-wrap gap-2">
            {allergens.may_contain.map((a) => (
              <Tag key={a.code} tone="muted">
                {a.label}
              </Tag>
            ))}
          </div>
        </div>
      ) : null}
      <div className="space-y-2">
        <div className="text-xs font-medium text-muted-foreground">Diet</div>
        <div className="flex flex-wrap gap-2">
          {diet.vegan ? <Tag tone="ok">Vegan</Tag> : null}
          {diet.vegetarian && !diet.vegan ? <Tag tone="ok">Vegetarian</Tag> : null}
          {diet.vegetarian === false ? <Tag tone="warn">Not vegetarian</Tag> : null}
          {diet.contains_egg ? <Tag tone="muted">Contains egg</Tag> : null}
          {diet.vegetarian === null ? <Tag tone="muted">Unknown</Tag> : null}
        </div>
        {diet.non_vegetarian_sources.length ? (
          <p className="text-xs text-muted-foreground">From: {diet.non_vegetarian_sources.join(", ")}</p>
        ) : null}
      </div>
      <p className="text-xs text-muted-foreground">
        Allergen detection reads the label text and can miss things OCR got wrong. Always check the pack if you have a
        serious allergy.
      </p>
    </div>
  )
}
