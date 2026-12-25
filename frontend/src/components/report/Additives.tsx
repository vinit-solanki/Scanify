import { CONCERN_STYLE } from "@/lib/format"
import type { Additive } from "@/lib/types"
import { cn } from "@/lib/utils"

const ORDER = { high: 0, moderate: 1, low: 2, none: 3 } as const

export function AdditiveList({ additives }: { additives: Additive[] }) {
  if (additives.length === 0) {
    return <p className="text-sm text-muted-foreground">No additives (E-numbers or INS codes) were detected.</p>
  }
  const sorted = [...additives].sort((a, b) => ORDER[a.concern] - ORDER[b.concern])
  return (
    <ul className="divide-y divide-border/60">
      {sorted.map((a) => {
        const style = CONCERN_STYLE[a.concern]
        return (
          <li key={`${a.code}-${a.name}`} className="flex flex-col gap-1 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
            <div className="min-w-0">
              <div className="text-sm font-medium">
                {a.name} {a.code ? <span className="text-muted-foreground">· {a.code}</span> : null}
              </div>
              <div className="text-xs text-muted-foreground capitalize">{a.category}</div>
              {a.note ? <p className="mt-1 text-xs leading-relaxed text-foreground/70">{a.note}</p> : null}
            </div>
            <span className={cn("shrink-0 self-start rounded-full px-2 py-0.5 text-xs ring-1", style.className)}>{style.label}</span>
          </li>
        )
      })}
    </ul>
  )
}
