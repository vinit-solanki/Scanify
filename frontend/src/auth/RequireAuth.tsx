import { useState } from "react"
import { Navigate, Outlet, useLocation } from "react-router-dom"
import { FullPageLoader } from "@/components/Loader"
import { useAuth } from "./AuthProvider"

export function RequireAuth() {
  const { status } = useAuth()
  const location = useLocation()
  if (status === "loading") return <FullPageLoader label="Restoring your session…" />
  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  }
  return <Outlet />
}

/**
 * For /login and /register: people who arrive already signed in go straight to the app.
 * After signing in *on* the page, the page itself navigates (e.g. new users to /app/scan).
 */
export function RedirectIfAuthenticated() {
  const { status } = useAuth()
  const location = useLocation()
  const [sawSignedOut, setSawSignedOut] = useState(false)
  if (status === "anonymous" && !sawSignedOut) setSawSignedOut(true)
  const from = (location.state as { from?: string } | null)?.from
  if (status === "loading") return <FullPageLoader />
  if (status === "authenticated" && !sawSignedOut) return <Navigate to={from ?? "/app"} replace />
  return <Outlet />
}
