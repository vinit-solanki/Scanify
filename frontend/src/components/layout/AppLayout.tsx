import { CreditCard, History, LayoutDashboard, LogOut, ScanLine, Settings } from "lucide-react"
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom"
import { toast } from "sonner"
import { useAuth } from "@/auth/AuthProvider"
import { useUsage } from "@/lib/queries"
import { cn } from "@/lib/utils"
import { Logo } from "../Logo"
import { Button } from "../ui/button"

const NAV = [
  { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/app/scan", label: "New scan", icon: ScanLine },
  { to: "/app/history", label: "History", icon: History },
  { to: "/app/settings", label: "Settings", icon: Settings },
  { to: "/app/billing", label: "Plan & billing", icon: CreditCard },
]

function UsageMeter() {
  const { data } = useUsage()
  if (!data) return null
  const pct = Math.min(100, (data.scans_used / Math.max(1, data.scans_limit)) * 100)
  return (
    <Link to="/app/billing" className="block space-y-2 rounded-xl bg-white/[0.03] p-3 ring-1 ring-white/5 hover:bg-white/[0.05]">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium">{data.plan_name} plan</span>
        <span className="text-muted-foreground tabular-nums">
          {data.scans_used}/{data.scans_limit} scans
        </span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-white/5">
        <div
          className={cn("h-full rounded-full", pct >= 90 ? "bg-rose-400" : pct >= 70 ? "bg-amber-400" : "bg-emerald-400")}
          style={{ width: `${pct}%` }}
        />
      </div>
      <div className="text-[11px] text-muted-foreground">
        Resets {new Date(data.period_end).toLocaleDateString(undefined, { month: "short", day: "numeric" })}
      </div>
    </Link>
  )
}

export function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  async function signOut() {
    await logout()
    toast.success("Signed out")
    navigate("/")
  }

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[16rem_1fr]">
      <aside className="sticky top-0 hidden h-dvh flex-col gap-6 border-r border-white/5 bg-black/20 p-4 lg:flex">
        <Logo to="/app" className="px-2 pt-1" />
        <nav className="flex flex-col gap-1">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition",
                  isActive ? "bg-white/[0.07] text-foreground" : "text-muted-foreground hover:bg-white/[0.04] hover:text-foreground",
                )
              }
            >
              <Icon className="size-4" />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto space-y-3">
          <UsageMeter />
          <div className="flex items-center justify-between gap-2 px-1">
            <div className="min-w-0">
              <div className="truncate text-sm font-medium">{user?.full_name || "Your account"}</div>
              <div className="truncate text-xs text-muted-foreground">{user?.email}</div>
            </div>
            <Button variant="ghost" size="icon-sm" onClick={() => void signOut()} aria-label="Sign out" title="Sign out">
              <LogOut />
            </Button>
          </div>
        </div>
      </aside>

      <div className="flex min-h-dvh flex-col pb-20 lg:pb-0">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-white/5 bg-background/80 px-4 backdrop-blur-xl lg:hidden">
          <Logo to="/app" />
          <Button variant="ghost" size="icon-sm" onClick={() => void signOut()} aria-label="Sign out">
            <LogOut />
          </Button>
        </header>
        <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-6 sm:px-6 lg:py-10">
          <Outlet />
        </main>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-white/5 bg-background/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl lg:hidden">
        {NAV.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn("flex flex-col items-center gap-1 py-2.5 text-[10px]", isActive ? "text-primary" : "text-muted-foreground")
            }
          >
            <Icon className="size-5" />
            {label.split(" ")[0]}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
