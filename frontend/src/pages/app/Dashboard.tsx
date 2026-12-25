import { ArrowRight, Gauge, Heart, ScanLine, TrendingUp } from "lucide-react"
import type { ReactNode } from "react"
import { Link } from "react-router-dom"
import { useAuth } from "@/auth/AuthProvider"
import { EmptyState, PageHeader } from "@/components/PageHeader"
import { ScorePill } from "@/components/ScoreRing"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/field"
import { relativeTime } from "@/lib/format"
import { useStats } from "@/lib/queries"

const CATEGORY_COLORS: Record<string, string> = {
  Excellent: "bg-emerald-400",
  Good: "bg-teal-400",
  Fair: "bg-amber-400",
  Poor: "bg-rose-400",
}

function StatCard({ icon, label, value, hint }: { icon: ReactNode; label: string; value: ReactNode; hint?: ReactNode }) {
  return (
    <div className="rounded-xl border border-border bg-card/60 p-4">
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        {icon}
        {label}
      </div>
      <div className="mt-2 text-2xl font-semibold tabular-nums">{value}</div>
      {hint ? <div className="mt-0.5 text-xs text-muted-foreground">{hint}</div> : null}
    </div>
  )
}

export function DashboardPage() {
  const { user } = useAuth()
  const { data: stats, isLoading } = useStats()
  const firstName = user?.full_name?.split(" ")[0]

  return (
    <>
      <PageHeader
        title={firstName ? `Hi, ${firstName}` : "Your dashboard"}
        description="Your scanning at a glance."
        actions={
          <Button asChild className="bg-gradient-to-r from-emerald-400 to-cyan-400 text-emerald-950">
            <Link to="/app/scan">
              <ScanLine /> New scan
            </Link>
          </Button>
        }
      />
      {isLoading || !stats ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
      ) : stats.total_scans === 0 ? (
        <EmptyState
          icon={<ScanLine className="size-6" />}
          title="Scan your first label"
          description="Take a photo of the nutrition table and ingredients on any packaged food. It takes about five seconds."
          action={
            <Button asChild>
              <Link to="/app/scan">Start scanning</Link>
            </Button>
          }
        />
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard icon={<ScanLine className="size-4" />} label="Total scans" value={stats.total_scans} />
            <StatCard
              icon={<Gauge className="size-4" />}
              label="This month"
              value={`${stats.usage.scans_used}/${stats.usage.scans_limit}`}
              hint={`${stats.usage.plan_name} plan`}
            />
            <StatCard
              icon={<TrendingUp className="size-4" />}
              label="Average score"
              value={stats.average_score !== null ? Math.round(stats.average_score) : "—"}
            />
            <StatCard icon={<Heart className="size-4" />} label="Favourites" value={stats.favorites} />
          </div>

          <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
            <section className="rounded-xl border border-border bg-card/60 p-5">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="font-semibold">Recent scans</h2>
                <Link to="/app/history" className="flex items-center gap-1 text-xs text-primary hover:underline">
                  View all <ArrowRight className="size-3" />
                </Link>
              </div>
              <ul className="divide-y divide-border/60">
                {stats.recent_scores.map((s) => (
                  <li key={s.id}>
                    <Link to={`/app/scans/${s.id}`} className="flex items-center gap-3 py-2.5 hover:text-primary">
                      <ScorePill score={s.score} />
                      <span className="min-w-0 flex-1 truncate text-sm">{s.title}</span>
                      <span className="shrink-0 text-xs text-muted-foreground">{relativeTime(s.created_at)}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>

            <div className="space-y-6">
              <section className="rounded-xl border border-border bg-card/60 p-5">
                <h2 className="mb-4 font-semibold">Score breakdown</h2>
                <div className="flex h-3 overflow-hidden rounded-full bg-white/5">
                  {["Excellent", "Good", "Fair", "Poor"].map((c) =>
                    stats.categories[c] ? (
                      <div
                        key={c}
                        className={CATEGORY_COLORS[c]}
                        style={{ width: `${(stats.categories[c] / stats.total_scans) * 100}%` }}
                        title={`${c}: ${stats.categories[c]}`}
                      />
                    ) : null,
                  )}
                </div>
                <ul className="mt-4 grid grid-cols-2 gap-2 text-sm">
                  {["Excellent", "Good", "Fair", "Poor"].map((c) => (
                    <li key={c} className="flex items-center gap-2">
                      <span className={`size-2.5 rounded-full ${CATEGORY_COLORS[c]}`} />
                      <span className="text-muted-foreground">{c}</span>
                      <span className="ml-auto tabular-nums">{stats.categories[c] ?? 0}</span>
                    </li>
                  ))}
                </ul>
              </section>
              {stats.top_concerns.length ? (
                <section className="rounded-xl border border-border bg-card/60 p-5">
                  <h2 className="mb-1 font-semibold">What keeps coming up</h2>
                  <p className="mb-4 text-xs text-muted-foreground">The most common issues across your scans.</p>
                  <ul className="space-y-2 text-sm">
                    {stats.top_concerns.map((c) => (
                      <li key={c.label} className="flex items-center justify-between gap-2">
                        <span>{c.label}</span>
                        <span className="rounded-full bg-white/5 px-2 py-0.5 text-xs tabular-nums text-muted-foreground">{c.count}×</span>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
            </div>
          </div>
        </div>
      )}
    </>
  )
}
