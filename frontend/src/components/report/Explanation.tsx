import { Bot, CheckCircle2, Lightbulb, Sparkles, XCircle } from "lucide-react"
import type { Explanation } from "@/lib/types"
import { Spinner } from "../Loader"
import { Section } from "./Section"

function List({ items, icon: Icon, className }: { items: string[]; icon: typeof CheckCircle2; className: string }) {
  return (
    <ul className="space-y-2">
      {items.map((item) => (
        <li key={item} className="flex items-start gap-2 text-sm leading-relaxed">
          <Icon className={`mt-0.5 size-4 shrink-0 ${className}`} />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  )
}

export function ExplanationCard({ explanation }: { explanation: Explanation }) {
  const pending = explanation.status === "pending"
  return (
    <Section
      title="What this means"
      icon={explanation.source === "ai" ? Sparkles : Bot}
      action={
        pending ? (
          <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
            <Spinner className="size-3.5" /> Writing AI insights…
          </span>
        ) : (
          <span className="text-xs text-muted-foreground">
            {explanation.source === "ai" ? "AI-written from the analysis" : "Generated from the analysis"}
          </span>
        )
      }
    >
      <div className="space-y-5">
        <p className="text-[15px] leading-relaxed text-foreground/90">{explanation.summary}</p>
        <div className="grid gap-5 md:grid-cols-2">
          {explanation.positives.length ? (
            <div className="space-y-2">
              <h4 className="text-xs font-semibold text-emerald-300 uppercase">The good</h4>
              <List items={explanation.positives} icon={CheckCircle2} className="text-emerald-300" />
            </div>
          ) : null}
          {explanation.concerns.length ? (
            <div className="space-y-2">
              <h4 className="text-xs font-semibold text-rose-300 uppercase">Watch out</h4>
              <List items={explanation.concerns} icon={XCircle} className="text-rose-300" />
            </div>
          ) : null}
        </div>
        {explanation.tips.length ? (
          <div className="space-y-2 rounded-lg bg-white/[0.03] p-4 ring-1 ring-white/5">
            <h4 className="text-xs font-semibold text-sky-300 uppercase">Tips</h4>
            <List items={explanation.tips} icon={Lightbulb} className="text-sky-300" />
          </div>
        ) : null}
        <p className="text-xs text-muted-foreground">General information, not medical advice.</p>
      </div>
    </Section>
  )
}
