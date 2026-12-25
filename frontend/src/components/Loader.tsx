import { Loader2 } from "lucide-react"
import { cn } from "@/lib/utils"

export function Spinner({ className }: { className?: string }) {
  return <Loader2 aria-hidden className={cn("size-4 animate-spin", className)} />
}

export function FullPageLoader({ label = "Loading…" }: { label?: string }) {
  return (
    <div role="status" className="grid min-h-[60vh] place-items-center text-sm text-muted-foreground">
      <div className="flex items-center gap-3">
        <Spinner className="size-5 text-primary" />
        {label}
      </div>
    </div>
  )
}
