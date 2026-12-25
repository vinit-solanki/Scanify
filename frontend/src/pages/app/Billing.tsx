import { useMutation, useQueryClient } from "@tanstack/react-query"
import { Check, Download, FlaskConical, Zap } from "lucide-react"
import { useEffect } from "react"
import { useSearchParams } from "react-router-dom"
import { toast } from "sonner"
import { useAuth } from "@/auth/AuthProvider"
import { Spinner } from "@/components/Loader"
import { PageHeader } from "@/components/PageHeader"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/field"
import { api, apiBlob, errorMessage } from "@/lib/api"
import { formatDate } from "@/lib/format"
import { keys, useMeta, useSubscription } from "@/lib/queries"
import type { User } from "@/lib/types"
import { cn } from "@/lib/utils"

export function BillingPage() {
  const { setUser } = useAuth()
  const qc = useQueryClient()
  const meta = useMeta()
  const sub = useSubscription()
  const [params, setParams] = useSearchParams()

  async function refreshPlan() {
    await Promise.all([qc.invalidateQueries({ queryKey: keys.subscription }), qc.invalidateQueries({ queryKey: keys.usage })])
    setUser(await api<User>("/users/me"))
  }

  useEffect(() => {
    const status = params.get("status")
    if (!status) return
    if (status === "success") toast.success("Welcome to Pro! Thanks for supporting Scanify.")
    if (status === "downgraded") toast.message("You're back on the Free plan.")
    if (status === "cancelled") toast.message("Checkout cancelled. No charge was made.")
    void refreshPlan()
    setParams({}, { replace: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const redirect = useMutation({
    mutationFn: (path: "/billing/checkout" | "/billing/portal") => api<{ url: string }>(path, { method: "POST" }),
    onSuccess: ({ url }) => window.location.assign(url),
    onError: (e) => toast.error(errorMessage(e)),
  })

  const exportCsv = useMutation({
    mutationFn: () => apiBlob("/scans/export.csv"),
    onSuccess: (blob) => {
      const href = URL.createObjectURL(blob)
      const a = Object.assign(document.createElement("a"), { href, download: `scanify-history-${new Date().toISOString().slice(0, 10)}.csv` })
      a.click()
      URL.revokeObjectURL(href)
    },
    onError: (e) => toast.error(errorMessage(e)),
  })

  if (sub.isLoading || !sub.data) return <Skeleton className="h-64" />
  const { plan, usage, billing_mode, renews_at } = sub.data
  const isPro = plan === "pro"
  const pct = Math.min(100, (usage.scans_used / Math.max(1, usage.scans_limit)) * 100)
  const plans = meta.data?.plans ?? []

  return (
    <>
      <PageHeader title="Plan & billing" />
      {billing_mode === "simulated" ? (
        <div className="mb-5 flex items-start gap-2 rounded-xl border border-sky-300/20 bg-sky-400/5 p-4 text-sm text-sky-100">
          <FlaskConical className="mt-0.5 size-4 shrink-0" />
          Payments aren't connected on this server, so upgrading is simulated and free. Add Stripe keys to take real payments.
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
        <section className="rounded-2xl border border-border bg-card/60 p-6">
          <div className="text-sm text-muted-foreground">Current plan</div>
          <div className="mt-1 flex items-center gap-2 text-2xl font-semibold">
            {usage.plan_name}
            {isPro ? <Zap className="size-5 text-amber-300" /> : null}
          </div>
          {renews_at ? <div className="text-xs text-muted-foreground">Renews {formatDate(renews_at)}</div> : null}
          <div className="mt-6 space-y-2">
            <div className="flex justify-between text-sm">
              <span>Scans this month</span>
              <span className="tabular-nums">
                {usage.scans_used} / {usage.scans_limit}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-white/5">
              <div className={cn("h-full rounded-full", pct >= 90 ? "bg-rose-400" : "bg-emerald-400")} style={{ width: `${pct}%` }} />
            </div>
            <div className="text-xs text-muted-foreground">Resets on {formatDate(usage.period_end)}</div>
          </div>
          <div className="mt-6 flex flex-wrap gap-2">
            {isPro ? (
              <>
                <Button variant="outline" disabled={redirect.isPending} onClick={() => redirect.mutate("/billing/portal")}>
                  {redirect.isPending ? <Spinner /> : null} {billing_mode === "simulated" ? "Downgrade to Free" : "Manage subscription"}
                </Button>
                <Button variant="outline" disabled={exportCsv.isPending} onClick={() => exportCsv.mutate()}>
                  {exportCsv.isPending ? <Spinner /> : <Download />} Export history (CSV)
                </Button>
              </>
            ) : billing_mode === "disabled" ? (
              <p className="text-sm text-muted-foreground">Paid plans are coming soon.</p>
            ) : (
              <Button
                className="bg-gradient-to-r from-emerald-400 to-cyan-400 text-emerald-950"
                disabled={redirect.isPending}
                onClick={() => redirect.mutate("/billing/checkout")}
              >
                {redirect.isPending ? <Spinner /> : <Zap />} Upgrade to Pro
              </Button>
            )}
          </div>
        </section>

        <section className="grid gap-4 sm:grid-cols-2">
          {plans.map((p) => (
            <div
              key={p.id}
              className={cn("rounded-2xl border p-5", p.id === plan ? "border-primary/50 bg-primary/5" : "border-border bg-card/40")}
            >
              <div className="flex items-center justify-between">
                <h3 className="font-semibold">{p.name}</h3>
                {p.id === plan ? <span className="text-xs text-primary">Current</span> : null}
              </div>
              <div className="mt-1 text-2xl font-bold">
                {p.price_monthly === 0 ? "$0" : `$${p.price_monthly}`}
                <span className="text-sm font-normal text-muted-foreground"> / month</span>
              </div>
              <ul className="mt-4 space-y-2 text-sm">
                {p.features.map((f) => (
                  <li key={f} className="flex items-start gap-2">
                    <Check className="mt-0.5 size-4 shrink-0 text-primary" /> {f}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </section>
      </div>
    </>
  )
}
