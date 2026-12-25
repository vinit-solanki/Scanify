import { Beaker, ClipboardList, Factory, FileText, Info, ListTree, Scale, ShieldCheck, TriangleAlert } from "lucide-react"
import type { ReactNode } from "react"
import { categoryTone, MODE_LABEL, NUTRI_COLORS, TONE } from "@/lib/format"
import type { AnalysisReport, Explanation, Mode } from "@/lib/types"
import { cn } from "@/lib/utils"
import { ScoreRing } from "../ScoreRing"
import { AdditiveList } from "./Additives"
import { AllergenDietSummary, PersonalAlerts } from "./Alerts"
import { ExplanationCard } from "./Explanation"
import { FactorList } from "./FactorList"
import { IngredientList } from "./Ingredients"
import { ModeTabs } from "./ModeTabs"
import { NutritionTable } from "./NutritionTable"
import { Section } from "./Section"

const PROCESSING_STYLE: Record<number, string> = {
  1: "bg-emerald-400/10 text-emerald-300 ring-emerald-400/25",
  2: "bg-sky-400/10 text-sky-300 ring-sky-400/25",
  3: "bg-amber-400/10 text-amber-300 ring-amber-400/25",
  4: "bg-rose-400/10 text-rose-300 ring-rose-400/25",
}

function Stat({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="space-y-1">
      <div className="text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{label}</div>
      <div>{children}</div>
    </div>
  )
}

export function ReportView({
  report,
  explanation,
  mode,
  onModeChange,
  modeBusy,
  rawText,
  header,
  explanationSlot,
}: {
  report: AnalysisReport
  explanation: Explanation
  mode: Mode
  onModeChange: (mode: Mode) => void
  modeBusy?: boolean
  rawText?: string
  header?: ReactNode
  /** Replaces the explanation card (e.g. the public demo when switching goals). */
  explanationSlot?: ReactNode
}) {
  const score = report.scores[mode]
  const tone = TONE[categoryTone(score.category)]
  const { confidence, nutri_score: nutri, processing } = report
  return (
    <div className="space-y-5">
      <section className="relative overflow-hidden rounded-2xl border border-border bg-card/70 p-5 sm:p-6">
        <div className="pointer-events-none absolute -top-24 -right-24 size-64 rounded-full bg-emerald-500/10 blur-3xl" />
        {header}
        <div className="relative grid gap-6 md:grid-cols-[auto_1fr] md:items-center">
          <ScoreRing score={score.value} label={score.category} className="mx-auto md:mx-0" />
          <div className="space-y-4">
            <div>
              <div className={cn("text-sm font-semibold", tone.text)}>{MODE_LABEL[mode]}</div>
              <p className="text-xl font-semibold tracking-tight sm:text-2xl">{score.verdict}</p>
            </div>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
              <Stat label="Nutri-Score">
                {nutri ? (
                  <span className="inline-flex items-center gap-2">
                    <span className={cn("grid size-7 place-items-center rounded-md text-sm font-bold", NUTRI_COLORS[nutri.grade])}>
                      {nutri.grade}
                    </span>
                    {nutri.partial ? <span className="text-xs text-muted-foreground">estimated</span> : null}
                  </span>
                ) : (
                  <span className="text-sm text-muted-foreground">Not enough data</span>
                )}
              </Stat>
              <Stat label="Processing">
                {processing.level ? (
                  <span className={cn("rounded-full px-2.5 py-1 text-xs ring-1", PROCESSING_STYLE[processing.level])}>
                    {processing.label}
                  </span>
                ) : (
                  <span className="text-sm text-muted-foreground">Unknown</span>
                )}
              </Stat>
              <Stat label="Data quality">
                <span
                  className={cn(
                    "text-sm font-medium capitalize",
                    confidence.level === "high" ? "text-emerald-300" : confidence.level === "medium" ? "text-amber-300" : "text-rose-300",
                  )}
                >
                  {confidence.level} · {Math.round(confidence.value * 100)}%
                </span>
              </Stat>
            </div>
          </div>
        </div>
        <div className="relative mt-6">
          <ModeTabs value={mode} onChange={onModeChange} scores={report.scores} disabled={modeBusy} />
        </div>
      </section>

      <PersonalAlerts report={report} />

      {report.warnings.length || confidence.notes.length ? (
        <div className="space-y-1.5 rounded-xl border border-amber-300/20 bg-amber-400/5 p-4 text-sm text-amber-100/90">
          {[...report.warnings, ...confidence.notes].map((w) => (
            <p key={w} className="flex items-start gap-2">
              <TriangleAlert className="mt-0.5 size-4 shrink-0 text-amber-300" />
              {w}
            </p>
          ))}
          {confidence.missing.length ? (
            <p className="flex items-start gap-2 text-amber-100/70">
              <Info className="mt-0.5 size-4 shrink-0 text-amber-300" />
              Not found on the label: {confidence.missing.join(", ")}.
            </p>
          ) : null}
        </div>
      ) : null}

      {explanationSlot ?? <ExplanationCard explanation={explanation} />}

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Why this score" icon={Scale}>
          <FactorList score={score} />
        </Section>
        <Section title="Nutrition" icon={ClipboardList}>
          <NutritionTable nutrition={report.nutrition} />
        </Section>
      </div>

      <Section title={`Ingredients${report.ingredients.count ? ` (${report.ingredients.count})` : ""}`} icon={ListTree}>
        <IngredientList items={report.ingredients.items} addedSugars={report.added_sugars} />
      </Section>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title={`Additives${report.additives.length ? ` (${report.additives.length})` : ""}`} icon={Beaker}>
          <AdditiveList additives={report.additives} />
        </Section>
        <Section title="Allergens & diet" icon={ShieldCheck}>
          <AllergenDietSummary report={report} />
        </Section>
      </div>

      {processing.markers.length ? (
        <Section title="Processing markers" icon={Factory}>
          <div className="flex flex-wrap gap-2">
            {processing.markers.map((m) => (
              <span key={m} className="rounded-full bg-white/5 px-2.5 py-1 text-xs text-muted-foreground ring-1 ring-white/10">
                {m}
              </span>
            ))}
          </div>
        </Section>
      ) : null}

      {rawText ? (
        <details className="group rounded-xl border border-border bg-card/40 p-5">
          <summary className="flex cursor-pointer list-none items-center gap-2 text-sm font-semibold tracking-wide text-foreground/90 uppercase">
            <FileText className="size-4 text-primary" /> Text we read from the label
            <span className="ml-auto text-xs font-normal text-muted-foreground normal-case group-open:hidden">Show</span>
          </summary>
          <pre className="custom-scrollbar mt-4 max-h-80 overflow-auto rounded-lg bg-black/30 p-4 text-xs leading-relaxed whitespace-pre-wrap text-muted-foreground">
            {rawText}
          </pre>
        </details>
      ) : null}
    </div>
  )
}
