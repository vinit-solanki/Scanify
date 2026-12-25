import { Menu, X } from "lucide-react"
import { useState } from "react"
import { Link, NavLink, Outlet } from "react-router-dom"
import { useAuth } from "@/auth/AuthProvider"
import { Logo } from "../Logo"
import { Button } from "../ui/button"

const LINKS = [
  { href: "/#how", label: "How it works" },
  { href: "/#features", label: "Features" },
  { href: "/#pricing", label: "Pricing" },
  { href: "/#faq", label: "FAQ" },
]

export function PublicHeader() {
  const { status } = useAuth()
  const [open, setOpen] = useState(false)
  return (
    <header className="sticky top-0 z-40 border-b border-white/5 bg-background/75 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
        <Logo />
        <nav className="hidden items-center gap-7 text-sm text-muted-foreground md:flex">
          {LINKS.map((l) => (
            <a key={l.href} href={l.href} className="transition hover:text-foreground">
              {l.label}
            </a>
          ))}
        </nav>
        <div className="hidden items-center gap-2 md:flex">
          {status === "authenticated" ? (
            <Button asChild>
              <Link to="/app">Open dashboard</Link>
            </Button>
          ) : (
            <>
              <Button variant="ghost" asChild>
                <Link to="/login">Sign in</Link>
              </Button>
              <Button asChild className="bg-gradient-to-r from-emerald-400 to-cyan-400 text-emerald-950">
                <Link to="/register">Get started free</Link>
              </Button>
            </>
          )}
        </div>
        <button className="md:hidden" onClick={() => setOpen((o) => !o)} aria-label="Toggle menu" aria-expanded={open}>
          {open ? <X /> : <Menu />}
        </button>
      </div>
      {open ? (
        <div className="space-y-1 border-t border-white/5 px-4 py-3 md:hidden">
          {LINKS.map((l) => (
            <a key={l.href} href={l.href} onClick={() => setOpen(false)} className="block rounded-md px-2 py-2 text-sm">
              {l.label}
            </a>
          ))}
          <div className="flex gap-2 pt-2">
            {status === "authenticated" ? (
              <Button asChild className="flex-1">
                <Link to="/app">Open dashboard</Link>
              </Button>
            ) : (
              <>
                <Button variant="outline" asChild className="flex-1">
                  <Link to="/login">Sign in</Link>
                </Button>
                <Button asChild className="flex-1">
                  <Link to="/register">Get started</Link>
                </Button>
              </>
            )}
          </div>
        </div>
      ) : null}
    </header>
  )
}

export function Footer() {
  return (
    <footer className="border-t border-white/5">
      <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div className="space-y-2">
          <Logo />
          <p className="max-w-sm text-xs">
            Scanify gives general nutrition information, not medical advice. Always check the pack and talk to a
            professional about your diet.
          </p>
        </div>
        <nav className="flex flex-wrap gap-x-6 gap-y-2">
          <NavLink to="/register" className="hover:text-foreground">
            Create account
          </NavLink>
          <NavLink to="/login" className="hover:text-foreground">
            Sign in
          </NavLink>
          <a href="/#pricing" className="hover:text-foreground">
            Pricing
          </a>
          <a href="/api/v1/docs" className="hover:text-foreground">
            API docs
          </a>
        </nav>
        <p className="text-xs">© {new Date().getFullYear()} Scanify</p>
      </div>
    </footer>
  )
}

export function PublicLayout() {
  return (
    <div className="flex min-h-dvh flex-col">
      <PublicHeader />
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
