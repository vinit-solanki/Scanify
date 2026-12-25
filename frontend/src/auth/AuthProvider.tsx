import { useQueryClient } from "@tanstack/react-query"
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react"
import { api, refreshSession, session } from "@/lib/api"
import type { TokenOut, User } from "@/lib/types"

type Status = "loading" | "authenticated" | "anonymous"

interface AuthContextValue {
  status: Status
  user: User | null
  login: (email: string, password: string) => Promise<User>
  register: (input: { email: string; password: string; full_name: string }) => Promise<User>
  logout: () => Promise<void>
  setUser: (user: User) => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [status, setStatus] = useState<Status>("loading")
  const [user, setUserState] = useState<User | null>(null)

  useEffect(() => {
    const unsubscribe = session.subscribe((next) => {
      setUserState(next?.user ?? null)
      setStatus(next ? "authenticated" : "anonymous")
      if (!next) queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== "meta" })
    })
    // Restore the session from the refresh cookie (if any) on first load.
    void refreshSession().then((restored) => {
      if (!restored) setStatus("anonymous")
    })
    return () => {
      unsubscribe()
    }
  }, [queryClient])

  const login = useCallback(async (email: string, password: string) => {
    const result = await api<TokenOut>("/auth/login", { method: "POST", json: { email, password }, auth: false })
    session.set(result)
    return result.user
  }, [])

  const register = useCallback(async (input: { email: string; password: string; full_name: string }) => {
    const result = await api<TokenOut>("/auth/register", { method: "POST", json: input, auth: false })
    session.set(result)
    return result.user
  }, [])

  const logout = useCallback(async () => {
    try {
      await api<void>("/auth/logout", { method: "POST", auth: false })
    } finally {
      session.set(null)
    }
  }, [])

  const setUser = useCallback((next: User) => setUserState(next), [])

  const value = useMemo(
    () => ({ status, user, login, register, logout, setUser }),
    [status, user, login, register, logout, setUser],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>")
  return ctx
}
