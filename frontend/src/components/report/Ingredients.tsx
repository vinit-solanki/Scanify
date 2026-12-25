import type { Ingredient } from "@/lib/types"
import { cn } from "@/lib/utils"

function IngredientChip({ item, highlight }: { item: Ingredient; highlight: Set<string> }) {
  const flagged = highlight.has(item.name.toLowerCase())
  return (
    <li
      className={cn(
        "rounded-lg px-2.5 py-1.5 text-sm ring-1",
        flagged ? "bg-amber-400/10 text-amber-200 ring-amber-400/25" : "bg-white/[0.03] ring-white/10",
      )}
    >
      <span>{item.name}</span>
      {item.percent !== null ? <span className="ml-1 text-xs text-muted-foreground">{item.percent}%</span> : null}
      {item.children.length ? (
        <span className="ml-1 text-xs text-muted-foreground">({item.children.map((c) => c.name).join(", ")})</span>
      ) : null}
    </li>
  )
}

export function IngredientList({ items, addedSugars }: { items: Ingredient[]; addedSugars: string[] }) {
  if (items.length === 0) {
    return <p className="text-sm text-muted-foreground">No ingredient list was found on this label.</p>
  }
  const highlight = new Set(addedSugars.map((s) => s.toLowerCase()))
  return (
    <div className="space-y-3">
      <p className="text-xs text-muted-foreground">Listed in order of weight: the first ingredients make up most of the product.</p>
      <ol className="flex flex-wrap gap-2">
        {items.map((item, i) => (
          <IngredientChip key={`${item.name}-${i}`} item={item} highlight={highlight} />
        ))}
      </ol>
      {addedSugars.length ? (
        <p className="text-xs text-amber-200/90">
          Added sugars found: {addedSugars.join(", ")}
        </p>
      ) : null}
    </div>
  )
}
