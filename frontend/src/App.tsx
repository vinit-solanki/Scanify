import { lazy, Suspense } from "react"
import { Route, Routes, useLocation } from "react-router-dom"
import { RedirectIfAuthenticated, RequireAuth } from "./auth/RequireAuth"
import { ErrorBoundary } from "./components/ErrorBoundary"
import { AppLayout } from "./components/layout/AppLayout"
import { PublicLayout } from "./components/layout/PublicLayout"
import { FullPageLoader } from "./components/Loader"
import { LandingPage } from "./pages/Landing"
import { NotFoundPage } from "./pages/NotFound"

// The signed-in app is split out so the landing page stays small and fast.
const named = <K extends string>(load: () => Promise<Record<K, React.ComponentType>>, name: K) =>
  lazy(() => load().then((m) => ({ default: m[name] })))

const LoginPage = named(() => import("./pages/auth/Login"), "LoginPage")
const RegisterPage = named(() => import("./pages/auth/Register"), "RegisterPage")
const ForgotPasswordPage = named(() => import("./pages/auth/ForgotPassword"), "ForgotPasswordPage")
const ResetPasswordPage = named(() => import("./pages/auth/ResetPassword"), "ResetPasswordPage")
const DashboardPage = named(() => import("./pages/app/Dashboard"), "DashboardPage")
const NewScanPage = named(() => import("./pages/app/NewScan"), "NewScanPage")
const ScanDetailPage = named(() => import("./pages/app/ScanDetail"), "ScanDetailPage")
const HistoryPage = named(() => import("./pages/app/History"), "HistoryPage")
const SettingsPage = named(() => import("./pages/app/Settings"), "SettingsPage")
const BillingPage = named(() => import("./pages/app/Billing"), "BillingPage")

export default function App() {
  const location = useLocation()
  return (
    <ErrorBoundary resetKey={location.pathname}>
    <Suspense fallback={<FullPageLoader />}>
      <Routes>
        <Route element={<PublicLayout />}>
          <Route index element={<LandingPage />} />
        </Route>
        <Route element={<RedirectIfAuthenticated />}>
          <Route path="login" element={<LoginPage />} />
          <Route path="register" element={<RegisterPage />} />
        </Route>
        <Route path="forgot-password" element={<ForgotPasswordPage />} />
        <Route path="reset-password" element={<ResetPasswordPage />} />
        <Route path="app" element={<RequireAuth />}>
          <Route element={<AppLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="scan" element={<NewScanPage />} />
            <Route path="history" element={<HistoryPage />} />
            <Route path="scans/:id" element={<ScanDetailPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="billing" element={<BillingPage />} />
          </Route>
        </Route>
        <Route element={<PublicLayout />}>
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </Suspense>
    </ErrorBoundary>
  )
}
