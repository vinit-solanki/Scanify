import { formatAmount, NUTRIENT_ROWS } from "@/lib/format"
import type { NutritionFacts } from "@/lib/types"
import { cn } from "@/lib/utils"

export function NutritionTable({ nutrition }: { nutrition: NutritionFacts }) {
  const per = nutrition.is_liquid ? "100 ml" : "100 g"
  const serving = nutrition.per_serving
  const rows = NUTRIENT_ROWS.filter(
    (row) => nutrition.per_100g[row.key] !== null || (serving && serving[row.key] !== null),
  )
  if (rows.length === 0) {
    return <p className="text-sm text-muted-foreground">No nutrition table was found on this label.</p>
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-xs text-muted-foreground">
            <th className="py-2 pr-4 font-medium">Nutrient</th>
            <th className="py-2 pr-4 text-right font-medium">Per {per}</th>
            {serving ? (
              <th className="py-2 text-right font-medium">
                Per serving{nutrition.serving_size_g ? ` (${nutrition.serving_size_g} ${nutrition.is_liquid ? "ml" : "g"})` : ""}
              </th>
            ) : null}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key} className="border-b border-border/50 last:border-0">
              <td className={cn("py-2 pr-4", row.indent ? "pl-4 text-muted-foreground" : "font-medium")}>{row.label}</td>
              <td className="py-2 pr-4 text-right tabular-nums">{formatAmount(nutrition.per_100g[row.key], row.unit)}</td>
              {serving ? <td className="py-2 text-right tabular-nums">{formatAmount(serving[row.key], row.unit)}</td> : null}
            </tr>
          ))}
        </tbody>
      </table>
      {nutrition.serving_size_text ? (
        <p className="mt-3 text-xs text-muted-foreground">Serving size on pack: {nutrition.serving_size_text}</p>
      ) : null}
    </div>
  )
}
