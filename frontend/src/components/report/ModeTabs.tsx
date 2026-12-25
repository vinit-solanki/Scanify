import { Activity, HeartPulse, Scale } from "lucide-react"
import { MODE_SHORT } from "@/lib/format"
import type { Mode, ScoreResult } from "@/lib/types"
import { cn } from "@/lib/utils"
import { ScorePill } from "../ScoreRing"

const ICONS = { general: Activity, diabetes: HeartPulse, weight_loss: Scale } as const
const ORDER: Mode[] = ["general", "diabetes", "weight_loss"]

export function ModeTabs({
  value,
  onChange,
  scores,
  disabled,
}: {
  value: Mode
  onChange: (mode: Mode) => void
  scores?: Record<Mode, ScoreResult>
  disabled?: boolean
}) {
  return (
    <div role="tablist" aria-label="Health goal" className="grid grid-cols-3 gap-1 rounded-xl bg-white/[0.04] p-1 ring-1 ring-white/5">
      {ORDER.map((mode) => {
        const Icon = ICONS[mode]
        const active = mode === value
        return (
          <button
            key={mode}
            type="button"
            role="tab"
            aria-selected={active}
            disabled={disabled}
            onClick={() => onChange(mode)}
            className={cn(
              "flex items-center justify-center gap-2 rounded-lg px-2 py-2 text-xs font-medium transition sm:text-sm",
              active ? "bg-white/10 text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground",
            )}
          >
            <Icon className="hidden size-4 shrink-0 min-[420px]:block" />
            <span className="truncate">{MODE_SHORT[mode]}</span>
            {scores ? <ScorePill score={scores[mode].value} className="hidden min-w-8 px-1.5 text-xs sm:inline-flex" /> : null}
          </button>
        )
      })}
    </div>
  )
}
