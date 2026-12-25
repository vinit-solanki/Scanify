import { Minus, Plus } from "lucide-react"
import { SEVERITY_STYLE } from "@/lib/format"
import type { ScoreResult } from "@/lib/types"
import { cn } from "@/lib/utils"

/** Explains the score: start value plus every adjustment, largest first. */
export function FactorList({ score }: { score: ScoreResult }) {
  const negatives = score.factors.filter((f) => f.impact < 0)
  const positives = score.factors.filter((f) => f.impact > 0)
  const max = Math.max(1, ...score.factors.map((f) => Math.abs(f.impact)))
  return (
    <div className="space-y-4">
      <p className="text-xs text-muted-foreground">
        Every product starts at {score.base}. These adjustments produce the final {score.value}/100.
      </p>
      {[...negatives, ...positives].length === 0 ? (
        <p className="text-sm text-muted-foreground">No notable factors were found.</p>
      ) : (
        <ul className="space-y-2.5">
          {[...negatives, ...positives].map((f) => (
            <li key={f.code} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1">
              <div className="min-w-0">
                <div className={cn("flex items-center gap-1.5 text-sm font-medium", SEVERITY_STYLE[f.severity])}>
                  {f.impact > 0 ? <Plus className="size-3.5" /> : <Minus className="size-3.5" />}
                  {f.label}
                </div>
                <div className="truncate text-xs text-muted-foreground" title={f.detail}>
                  {f.detail}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <div className="hidden h-1.5 w-20 overflow-hidden rounded-full bg-white/5 sm:block">
                  <div
                    className={cn("h-full rounded-full", f.impact > 0 ? "bg-emerald-400" : f.severity === "high" ? "bg-rose-400" : "bg-amber-400")}
                    style={{ width: `${(Math.abs(f.impact) / max) * 100}%` }}
                  />
                </div>
                <span className={cn("w-12 text-right text-sm font-semibold tabular-nums", f.impact > 0 ? "text-emerald-300" : "text-rose-300")}>
                  {f.impact > 0 ? "+" : ""}
                  {f.impact.toFixed(1).replace(/\.0$/, "")}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
