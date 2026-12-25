import { useMutation } from "@tanstack/react-query"
import {
  Activity,
  ArrowRight,
  Beaker,
  Bot,
  Camera,
  Check,
  FileSpreadsheet,
  HeartPulse,
  History,
  Lock,
  Scale,
  ShieldAlert,
  Sparkles,
  Wheat,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import { toast } from "sonner"
import { useAuth } from "@/auth/AuthProvider"
import { ReportView } from "@/components/report/ReportView"
import { ScanInput, type ScanInputValue } from "@/components/ScanInput"
import { Button } from "@/components/ui/button"
import { api, ApiError, errorMessage, warmUp } from "@/lib/api"
import { MODE_LABEL } from "@/lib/format"
import { useMeta } from "@/lib/queries"
import type { DemoResult, Mode, Plan } from "@/lib/types"

const STEPS = [
  { icon: Camera, title: "Snap the back of the pack", text: "Photo or pasted text. We read the nutrition table and ingredient list, even multi-column ones." },
  { icon: Scale, title: "Get a score for your goal", text: "General health, diabetes or weight loss, each with its own rules. Every point is explained." },
  { icon: Bot, title: "Understand it in plain words", text: "What's good, what to watch, and practical tips. Your history is saved for comparisons." },
]

const FEATURES = [
  { icon: Scale, title: "Explainable scores", text: "No black box: see the exact factors (sugars, saturated fat, fibre, processing…) behind each score." },
  { icon: ShieldAlert, title: "Allergen alerts", text: "The 14 major allergens plus “may contain” warnings, highlighted for the allergens you care about." },
  { icon: Beaker, title: "Additive decoder", text: "E-numbers and INS codes translated, with what is known about each one and how concerned to be." },
  { icon: Wheat, title: "Real label parsing", text: "Per 100 g vs per serving, kJ vs kcal, salt vs sodium and common OCR misreads are handled for you." },
  { icon: History, title: "History & insights", text: "Search, favourite and compare everything you've scanned. Spot what you buy most." },
  { icon: FileSpreadsheet, title: "Nutri-Score & NOVA", text: "Standard Nutri-Score grade and an ultra-processing estimate alongside the goal-specific score." },
]

const MODES = [
  { id: "general" as Mode, icon: Activity, text: "Balanced view of sugar, salt, saturated fat, fibre, protein and how processed it is." },
  { id: "diabetes" as Mode, icon: HeartPulse, text: "Weighs sugars, net carbs, fibre and fast-digesting starches much more heavily." },
  { id: "weight_loss" as Mode, icon: Scale, text: "Focuses on calorie density, fat, sugar and the protein and fibre that keep you full." },
]

const FAQ = [
  ["Is Scanify free?", "Yes. The free plan includes monthly scans with every feature that matters. Pro raises the limit and adds CSV export."],
  ["How accurate is it?", "Scores come from the label itself, using published nutrition guidance. Photo quality matters: we show a data-quality rating and tell you when something couldn't be read."],
  ["Is this medical advice?", "No. Scanify is general nutrition information to help you compare products. Talk to your doctor or dietitian about your diet."],
  ["What happens to my photos?", "Photos are read and discarded; only the extracted text and the analysis are saved to your history. You can delete scans or your whole account at any time."],
]

const FALLBACK_PLANS: Plan[] = [
  { id: "free", name: "Free", price_monthly: 0, currency: "USD", monthly_scans: 30, features: ["30 scans per month", "Photo OCR and text analysis", "General, diabetes and weight-loss scores", "Allergen and diet alerts", "AI explanations", "Scan history"] },
  { id: "pro", name: "Pro", price_monthly: 4.99, currency: "USD", monthly_scans: 1000, features: ["1000 scans per month", "Everything in Free", "CSV export of your history", "Support the project"] },
]

function DemoSection() {
  const meta = useMeta()
  const [result, setResult] = useState<DemoResult | null>(null)
  const [mode, setMode] = useState<Mode>("general")
  const resultRef = useRef<HTMLDivElement>(null)

  const demo = useMutation({
    mutationFn: (input: ScanInputValue) => {
      const form = new FormData()
      if (input.image) form.append("image", input.image)
      if (input.text) form.append("text", input.text)
      form.append("mode", input.mode)
      return api<DemoResult>("/demo/analyze", { method: "POST", form, auth: false })
    },
    onSuccess: (data) => {
      setResult(data)
      setMode(data.report.mode)
      requestAnimationFrame(() => resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }))
    },
    onError: (error) => {
      if (error instanceof ApiError && error.code === "rate_limited") {
        toast.error("You've used the free demo a few times. Create a free account to keep scanning.")
      } else toast.error(errorMessage(error))
    },
  })

  return (
    <>
      <div className="rounded-2xl border border-white/10 bg-card/70 p-5 shadow-2xl shadow-emerald-500/5 backdrop-blur sm:p-6">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="font-semibold">Try it now</h2>
            <p className="text-xs text-muted-foreground">No account needed. Nothing is saved.</p>
          </div>
          <Sparkles className="size-5 text-primary" />
        </div>
        <ScanInput
          compact
          onSubmit={(value) => demo.mutate(value)}
          busy={demo.isPending}
          maxMb={meta.data?.limits.max_upload_mb}
          maxChars={meta.data?.limits.max_text_chars}
        />
      </div>
      {result ? (
        <div ref={resultRef} className="col-span-full scroll-mt-24 pt-6 lg:pt-10">
          <ReportView
            report={result.report}
            explanation={result.explanation}
            mode={mode}
            onModeChange={setMode}
            rawText={result.raw_text}
            explanationSlot={
              mode !== result.report.mode ? (
                <div className="rounded-xl border border-primary/20 bg-primary/5 p-5 text-sm">
                  The plain-language explanation was written for <strong>{MODE_LABEL[result.report.mode]}</strong>.{" "}
                  <Link to="/register" className="font-medium text-primary hover:underline">
                    Create a free account
                  </Link>{" "}
                  for AI explanations in every goal and a saved history.
                </div>
              ) : undefined
            }
          />
          <div className="mt-6 flex flex-col items-center gap-3 rounded-2xl border border-primary/20 bg-gradient-to-br from-emerald-500/10 to-cyan-500/5 p-6 text-center">
            <p className="font-medium">Like it? Save every scan, set your allergens and get AI insights.</p>
            <Button asChild className="bg-gradient-to-r from-emerald-400 to-cyan-400 text-emerald-950">
              <Link to="/register">
                Create a free account <ArrowRight />
              </Link>
            </Button>
          </div>
        </div>
      ) : null}
    </>
  )
}

function Pricing() {
  const { data } = useMeta()
  const { status } = useAuth()
  const plans = data?.plans ?? FALLBACK_PLANS
  return (
    <div className="mx-auto grid max-w-3xl gap-5 md:grid-cols-2">
      {plans.map((plan) => {
        const pro = plan.id === "pro"
        return (
          <div
            key={plan.id}
            className={
              pro
                ? "relative rounded-2xl border border-primary/40 bg-gradient-to-b from-emerald-500/10 to-transparent p-6"
                : "rounded-2xl border border-border bg-card/50 p-6"
            }
          >
            {pro ? (
              <span className="absolute -top-3 left-6 rounded-full bg-primary px-2.5 py-0.5 text-xs font-semibold text-primary-foreground">
                For daily shoppers
              </span>
            ) : null}
            <h3 className="text-lg font-semibold">{plan.name}</h3>
            <div className="mt-2 flex items-baseline gap-1">
              <span className="text-4xl font-bold">{plan.price_monthly === 0 ? "$0" : `$${plan.price_monthly}`}</span>
              <span className="text-sm text-muted-foreground">/ month</span>
            </div>
            <ul className="mt-5 space-y-2.5 text-sm">
              {plan.features.map((f) => (
                <li key={f} className="flex items-start gap-2">
                  <Check className="mt-0.5 size-4 shrink-0 text-primary" />
                  {f}
                </li>
              ))}
            </ul>
            <Button asChild className="mt-6 w-full" variant={pro ? "default" : "outline"}>
              <Link to={status === "authenticated" ? (pro ? "/app/billing" : "/app") : "/register"}>
                {pro ? "Go Pro" : "Start free"}
              </Link>
            </Button>
          </div>
        )
      })}
    </div>
  )
}

export function LandingPage() {
  useEffect(() => {
    void warmUp() // wake the free-tier API while the visitor reads the hero
  }, [])

  return (
    <div className="overflow-x-clip">
      <section className="relative">
        <div className="pointer-events-none absolute inset-0 bg-grid [mask-image:radial-gradient(ellipse_at_top,black_30%,transparent_70%)]" />
        <div className="pointer-events-none absolute -top-40 left-1/2 h-[30rem] w-[60rem] -translate-x-1/2 rounded-full bg-emerald-500/15 blur-[120px]" />
        <div className="relative mx-auto grid max-w-6xl gap-10 px-4 pt-14 pb-16 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:pt-20">
          <div className="space-y-7 lg:pt-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-400/25 bg-emerald-400/10 px-3 py-1 text-xs font-medium text-emerald-200">
              <span className="size-1.5 rounded-full bg-emerald-400" /> Food labels, decoded for your goal
            </div>
            <h1 className="text-4xl leading-[1.05] font-bold tracking-tight sm:text-5xl lg:text-6xl">
              Know what's in it <span className="text-gradient">before it's in you.</span>
            </h1>
            <p className="max-w-xl text-lg text-muted-foreground">
              Photograph any packaged food label. Scanify reads the nutrition table and ingredients and tells you in
              seconds how it fits general health, diabetes or weight loss, and exactly why.
            </p>
            <div className="flex flex-wrap gap-3">
              <Button asChild size="lg" className="bg-gradient-to-r from-emerald-400 to-cyan-400 font-semibold text-emerald-950">
                <Link to="/register">
                  Start free <ArrowRight />
                </Link>
              </Button>
              <Button asChild size="lg" variant="outline">
                <a href="#how">See how it works</a>
              </Button>
            </div>
            <ul className="grid gap-2 text-sm text-muted-foreground sm:grid-cols-2">
              {["Free plan, no card needed", "Explains every point of the score", "Allergen & additive alerts", "Works with photos or pasted text"].map(
                (t) => (
                  <li key={t} className="flex items-center gap-2">
                    <Check className="size-4 text-primary" /> {t}
                  </li>
                ),
              )}
            </ul>
          </div>
          <DemoSection />
        </div>
      </section>

      <section id="how" className="scroll-mt-20 border-t border-white/5 py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="text-center text-3xl font-bold tracking-tight">How it works</h2>
          <div className="mt-10 grid gap-5 md:grid-cols-3">
            {STEPS.map(({ icon: Icon, title, text }, i) => (
              <div key={title} className="rounded-2xl border border-border bg-card/50 p-6">
                <div className="mb-4 flex items-center gap-3">
                  <span className="grid size-10 place-items-center rounded-xl bg-primary/10 text-primary">
                    <Icon className="size-5" />
                  </span>
                  <span className="text-xs font-semibold text-muted-foreground">STEP {i + 1}</span>
                </div>
                <h3 className="font-semibold">{title}</h3>
                <p className="mt-1.5 text-sm text-muted-foreground">{text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="py-4">
        <div className="mx-auto grid max-w-6xl gap-5 px-4 sm:px-6 md:grid-cols-3">
          {MODES.map(({ id, icon: Icon, text }) => (
            <div key={id} className="rounded-2xl bg-gradient-to-br from-white/[0.06] to-transparent p-6 ring-1 ring-white/10">
              <Icon className="size-6 text-primary" />
              <h3 className="mt-3 font-semibold">{MODE_LABEL[id]}</h3>
              <p className="mt-1 text-sm text-muted-foreground">{text}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="features" className="scroll-mt-20 py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="text-center text-3xl font-bold tracking-tight">Everything on the label, made useful</h2>
          <p className="mx-auto mt-3 max-w-2xl text-center text-muted-foreground">
            Built on published nutrition guidance (Nutri-Score, NOVA, EU and US reference intakes), not guesswork.
          </p>
          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <div key={title} className="rounded-2xl border border-border bg-card/40 p-6 transition hover:border-primary/30">
                <Icon className="size-5 text-primary" />
                <h3 className="mt-3 font-semibold">{title}</h3>
                <p className="mt-1.5 text-sm text-muted-foreground">{text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="pricing" className="scroll-mt-20 border-t border-white/5 py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="text-center text-3xl font-bold tracking-tight">Simple pricing</h2>
          <p className="mt-3 mb-10 text-center text-muted-foreground">Start free. Upgrade only if you scan a lot.</p>
          <Pricing />
        </div>
      </section>

      <section id="faq" className="scroll-mt-20 py-20">
        <div className="mx-auto max-w-3xl px-4 sm:px-6">
          <h2 className="text-center text-3xl font-bold tracking-tight">Questions</h2>
          <div className="mt-8 divide-y divide-border rounded-2xl border border-border bg-card/40">
            {FAQ.map(([q, a]) => (
              <details key={q} className="group p-5">
                <summary className="flex cursor-pointer list-none items-center justify-between font-medium">
                  {q}
                  <span className="text-muted-foreground transition group-open:rotate-45">+</span>
                </summary>
                <p className="mt-2 text-sm text-muted-foreground">{a}</p>
              </details>
            ))}
          </div>
          <p className="mt-8 flex items-center justify-center gap-2 text-xs text-muted-foreground">
            <Lock className="size-3.5" /> Passwords are hashed with Argon2. Sessions use httpOnly cookies.
          </p>
        </div>
      </section>
    </div>
  )
}
